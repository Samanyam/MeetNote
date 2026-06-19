"""
Transcription Service - Converts audio chunks to text using Whisper (local)
or Azure Speech (cloud). Includes speaker diarization via pyannote.audio.
"""
import asyncio
import base64
import io
import json
import logging
import time
from dataclasses import dataclass, field
from typing import List, Optional
import numpy as np
import redis.asyncio as aioredis
from app.config import get_settings
from app.services.audio_processor import AudioProcessor

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class TranscriptEntry:
    speaker_id: str
    speaker_name: Optional[str]
    text: str
    start_time: float
    end_time: float
    confidence: float = 1.0
    language: str = "en"


class WhisperTranscriber:
    """Local Whisper transcription. Loads model once and reuses it."""

    _model = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            import whisper
            logger.info("Loading Whisper model: %s", settings.whisper_model)
            cls._model = whisper.load_model(settings.whisper_model)
        return cls._model

    def transcribe(self, audio_data: bytes) -> dict:
        import whisper
        model = self.get_model()
        wav_bytes = AudioProcessor.convert_to_wav(
            AudioProcessor.normalize_audio(audio_data)
        )
        audio_array = np.frombuffer(wav_bytes[44:], dtype=np.int16).astype(np.float32) / 32768.0
        result = model.transcribe(
            audio_array,
            language="en",
            task="transcribe",
            fp16=False,
            verbose=False,
        )
        return result


class AzureSpeechTranscriber:
    """Azure Cognitive Services Speech-to-Text with real-time streaming."""

    async def transcribe(self, audio_data: bytes) -> dict:
        import azure.cognitiveservices.speech as speechsdk
        speech_config = speechsdk.SpeechConfig(
            subscription=settings.azure_speech_key,
            region=settings.azure_speech_region,
        )
        speech_config.speech_recognition_language = "en-US"

        wav_bytes = AudioProcessor.convert_to_wav(audio_data)
        audio_input = speechsdk.AudioConfig(stream=speechsdk.audio.PushAudioInputStream())

        recognizer = speechsdk.SpeechRecognizer(speech_config=speech_config, audio_config=audio_input)
        result = recognizer.recognize_once_async().get()

        if result.reason == speechsdk.ResultReason.RecognizedSpeech:
            return {"text": result.text, "segments": [{"text": result.text, "start": 0, "end": 5}]}
        return {"text": "", "segments": []}


class SpeakerDiarizer:
    """Speaker diarization using pyannote.audio."""

    _pipeline = None

    @classmethod
    def get_pipeline(cls):
        if cls._pipeline is None:
            try:
                from pyannote.audio import Pipeline
                logger.info("Loading pyannote diarization pipeline")
                cls._pipeline = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1",
                    use_auth_token=settings.huggingface_token,
                )
            except Exception as e:
                logger.warning("Pyannote not available: %s. Using fallback speaker IDs.", e)
                cls._pipeline = None
        return cls._pipeline

    def diarize(self, audio_data: bytes) -> List[dict]:
        """Returns list of {speaker, start, end} segments."""
        pipeline = self.get_pipeline()
        if not pipeline:
            return [{"speaker": "SPEAKER_00", "start": 0.0, "end": 5.0}]

        wav_bytes = AudioProcessor.convert_to_wav(audio_data)
        import tempfile, os
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(wav_bytes)
            tmp_path = f.name

        try:
            diarization = pipeline(tmp_path)
            segments = []
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                segments.append({
                    "speaker": speaker,
                    "start": turn.start,
                    "end": turn.end,
                })
            return segments
        finally:
            os.unlink(tmp_path)


class TranscriptionService:
    """
    Consumes audio chunks from Redis, runs transcription + diarization,
    and publishes TranscriptEntry results back to Redis.
    """

    def __init__(self, meeting_id: str):
        self.meeting_id = meeting_id
        self._whisper = WhisperTranscriber()
        self._diarizer = SpeakerDiarizer()
        self._redis: Optional[aioredis.Redis] = None
        self._transcript: List[TranscriptEntry] = []
        self._start_time = time.time()
        self._speaker_names: dict = {}  # speaker_id -> name mapping

    async def _get_redis(self) -> aioredis.Redis:
        if not self._redis:
            self._redis = await aioredis.from_url(settings.redis_url)
        return self._redis

    async def process_chunk(self, audio_data: bytes) -> Optional[TranscriptEntry]:
        """Process a single audio chunk and return transcript entry."""
        loop = asyncio.get_event_loop()

        # Run CPU-bound transcription in thread pool
        result = await loop.run_in_executor(
            None, self._whisper.transcribe, audio_data
        )

        text = result.get("text", "").strip()
        if not text:
            return None

        # Run diarization
        try:
            diarization = await loop.run_in_executor(
                None, self._diarizer.diarize, audio_data
            )
            speaker_id = diarization[0]["speaker"] if diarization else "SPEAKER_00"
        except Exception as e:
            logger.warning("Diarization failed: %s", e)
            speaker_id = "SPEAKER_00"

        elapsed = time.time() - self._start_time
        entry = TranscriptEntry(
            speaker_id=speaker_id,
            speaker_name=self._speaker_names.get(speaker_id),
            text=text,
            start_time=elapsed,
            end_time=elapsed + 5.0,
        )
        self._transcript.append(entry)
        await self._publish_entry(entry)
        return entry

    async def _publish_entry(self, entry: TranscriptEntry) -> None:
        r = await self._get_redis()
        payload = json.dumps({
            "meeting_id": self.meeting_id,
            "speaker_id": entry.speaker_id,
            "speaker_name": entry.speaker_name,
            "text": entry.text,
            "start_time": entry.start_time,
            "end_time": entry.end_time,
            "confidence": entry.confidence,
        })
        await r.publish(f"transcript:{self.meeting_id}", payload)
        await r.rpush(f"transcript_list:{self.meeting_id}", payload)
        await r.expire(f"transcript_list:{self.meeting_id}", 86400)

    async def listen_and_process(self) -> None:
        """Subscribe to audio channel and process chunks in real-time."""
        r = await self._get_redis()
        pubsub = r.pubsub()
        await pubsub.subscribe(f"audio:{self.meeting_id}")
        logger.info("Transcription service listening for meeting %s", self.meeting_id)

        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            try:
                data = json.loads(message["data"])
                audio_bytes = base64.b64decode(data["data"])
                await self.process_chunk(audio_bytes)
            except Exception as e:
                logger.error("Error processing audio chunk: %s", e)

    def update_speaker_name(self, speaker_id: str, name: str) -> None:
        self._speaker_names[speaker_id] = name

    def get_full_transcript(self) -> List[TranscriptEntry]:
        return self._transcript

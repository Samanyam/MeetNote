"""
Audio Processor - Captures meeting audio in real-time and streams chunks
to the transcription service via Redis pub/sub.
Supports: platform API streams, system loopback (PyAudio), virtual devices.
"""
import asyncio
import io
import logging
import struct
import time
from typing import AsyncGenerator, Callable, Optional
import numpy as np
import redis.asyncio as aioredis
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

CHUNK_DURATION_SECONDS = 5
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_SIZE = SAMPLE_RATE * CHUNK_DURATION_SECONDS  # samples per chunk


class AudioChunk:
    def __init__(self, data: bytes, timestamp: float, meeting_id: str, sequence: int):
        self.data = data
        self.timestamp = timestamp
        self.meeting_id = meeting_id
        self.sequence = sequence


class PyAudioCapture:
    """Capture audio from system loopback or virtual audio device."""

    def __init__(self, device_index: Optional[int] = None):
        self.device_index = device_index
        self._stream = None
        self._pa = None

    def start(self):
        import pyaudio
        self._pa = pyaudio.PyAudio()
        self._stream = self._pa.open(
            format=pyaudio.paInt16,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            input=True,
            input_device_index=self.device_index,
            frames_per_buffer=1024,
        )
        logger.info("PyAudio capture started (device=%s)", self.device_index)

    def read_chunk(self) -> bytes:
        if not self._stream:
            raise RuntimeError("Stream not started")
        frames = []
        for _ in range(0, SAMPLE_RATE // 1024 * CHUNK_DURATION_SECONDS):
            frames.append(self._stream.read(1024, exception_on_overflow=False))
        return b"".join(frames)

    def stop(self):
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
        if self._pa:
            self._pa.terminate()


class AudioProcessor:
    """
    Main audio processing pipeline.
    Captures audio in chunks and publishes to Redis for transcription workers.
    """

    def __init__(self, meeting_id: str):
        self.meeting_id = meeting_id
        self._running = False
        self._sequence = 0
        self._redis: Optional[aioredis.Redis] = None
        self._channel = f"audio:{meeting_id}"

    async def _get_redis(self) -> aioredis.Redis:
        if not self._redis:
            self._redis = await aioredis.from_url(settings.redis_url)
        return self._redis

    async def process_raw_audio(self, audio_data: bytes) -> None:
        """Accept a raw audio chunk (from WebSocket/API) and publish it."""
        chunk = AudioChunk(
            data=audio_data,
            timestamp=time.time(),
            meeting_id=self.meeting_id,
            sequence=self._sequence,
        )
        self._sequence += 1
        await self._publish(chunk)

    async def _publish(self, chunk: AudioChunk) -> None:
        import json, base64
        r = await self._get_redis()
        payload = json.dumps({
            "meeting_id": chunk.meeting_id,
            "sequence": chunk.sequence,
            "timestamp": chunk.timestamp,
            "data": base64.b64encode(chunk.data).decode(),
        })
        await r.publish(self._channel, payload)
        # Also push to list for durability
        await r.lpush(f"audio_queue:{self.meeting_id}", payload)
        await r.expire(f"audio_queue:{self.meeting_id}", 7200)  # 2 hour TTL

    async def start_loopback_capture(self, device_index: Optional[int] = None) -> None:
        """Start capturing from system audio loopback in background."""
        self._running = True
        capture = PyAudioCapture(device_index)

        def _run_capture():
            capture.start()
            while self._running:
                data = capture.read_chunk()
                asyncio.run_coroutine_threadsafe(
                    self.process_raw_audio(data),
                    asyncio.get_event_loop(),
                )
            capture.stop()

        import concurrent.futures
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as pool:
            await loop.run_in_executor(pool, _run_capture)

    def stop(self):
        self._running = False

    @staticmethod
    def convert_to_wav(pcm_data: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
        """Convert raw PCM int16 to WAV bytes."""
        import wave
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)  # int16 = 2 bytes
            wf.setframerate(sample_rate)
            wf.writeframes(pcm_data)
        return buf.getvalue()

    @staticmethod
    def normalize_audio(pcm_data: bytes) -> bytes:
        """Normalize audio volume."""
        arr = np.frombuffer(pcm_data, dtype=np.int16).astype(np.float32)
        max_val = np.abs(arr).max()
        if max_val > 0:
            arr = arr / max_val * 32767 * 0.9
        return arr.astype(np.int16).tobytes()

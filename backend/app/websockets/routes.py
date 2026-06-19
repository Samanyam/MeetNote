"""WebSocket routes for real-time audio ingestion + transcript/summary streaming."""
import asyncio
import base64
import json
import logging
import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.config import get_settings
from app.services.audio_processor import AudioProcessor
from app.websockets.connection_manager import manager

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter()


@router.websocket("/ws/audio/{meeting_id}")
async def audio_ingest_ws(websocket: WebSocket, meeting_id: str):
    """
    Bots / clients stream raw PCM audio bytes here.
    Audio is forwarded to the AudioProcessor -> Redis -> transcription workers.
    """
    await websocket.accept()
    processor = AudioProcessor(meeting_id)
    logger.info("Audio ingest WS open for meeting %s", meeting_id)
    try:
        while True:
            data = await websocket.receive_bytes()
            await processor.process_raw_audio(data)
    except WebSocketDisconnect:
        logger.info("Audio ingest WS closed for meeting %s", meeting_id)


@router.websocket("/ws/meeting/{meeting_id}")
async def meeting_stream_ws(websocket: WebSocket, meeting_id: str):
    """
    Frontend clients connect here to receive live transcript + summary updates.
    Bridges Redis pub/sub channels to the WebSocket.
    """
    await manager.connect(websocket, meeting_id)
    redis = await aioredis.from_url(settings.redis_url)
    pubsub = redis.pubsub()
    await pubsub.subscribe(f"transcript:{meeting_id}", f"summary:{meeting_id}")

    async def _relay():
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            channel = message["channel"].decode()
            payload = json.loads(message["data"])
            event = "transcript" if "transcript" in channel else "summary_update"
            await manager.broadcast(meeting_id, event, payload)

    relay_task = asyncio.create_task(_relay())
    try:
        while True:
            # Keep connection alive; handle client pings / speaker renames
            msg = await websocket.receive_text()
            data = json.loads(msg)
            if data.get("action") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket, meeting_id)
        relay_task.cancel()
        await pubsub.unsubscribe()
        await redis.close()

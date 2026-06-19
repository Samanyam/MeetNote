"""WebSocket Connection Manager for real-time transcript and summary streaming."""
import json
import logging
from collections import defaultdict
from typing import Dict, List, Optional, Set
from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        # meeting_id -> set of WebSocket connections
        self._connections: Dict[str, Set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, meeting_id: str) -> None:
        await websocket.accept()
        self._connections[meeting_id].add(websocket)
        logger.info("WS client connected to meeting %s (total: %d)",
                    meeting_id, len(self._connections[meeting_id]))

    def disconnect(self, websocket: WebSocket, meeting_id: str) -> None:
        self._connections[meeting_id].discard(websocket)
        logger.info("WS client disconnected from meeting %s", meeting_id)

    async def broadcast(self, meeting_id: str, event_type: str, data: dict) -> None:
        """Send a JSON event to all clients watching a meeting."""
        message = json.dumps({"type": event_type, "data": data})
        dead = set()
        for ws in list(self._connections.get(meeting_id, set())):
            try:
                await ws.send_text(message)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self._connections[meeting_id].discard(ws)

    async def send_transcript(self, meeting_id: str, entry: dict) -> None:
        await self.broadcast(meeting_id, "transcript", entry)

    async def send_summary_update(self, meeting_id: str, summary: dict) -> None:
        await self.broadcast(meeting_id, "summary_update", summary)

    async def send_meeting_event(self, meeting_id: str, event: str, payload: dict = None) -> None:
        await self.broadcast(meeting_id, event, payload or {})

    def get_connection_count(self, meeting_id: str) -> int:
        return len(self._connections.get(meeting_id, set()))


# Global singleton
manager = ConnectionManager()

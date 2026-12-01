"""Real-time WebSocket connection manager with event_id and monotonic sequence tracking."""

import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

from fastapi import WebSocket


class WebSocketManager:
    """Manages channel-scoped WebSocket connections for KDS and POS live sync."""

    def __init__(self) -> None:
        self._channels: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._sequence: int = 0

    @staticmethod
    def kds_channel(outlet_id: int, station_id: Optional[int] = None) -> str:
        return f"kds:{outlet_id}:{station_id if station_id is not None else 'all'}"

    @staticmethod
    def pos_channel(outlet_id: int) -> str:
        return f"pos:{outlet_id}"

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._channels[channel].add(websocket)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        self._channels[channel].discard(websocket)
        if not self._channels[channel]:
            self._channels.pop(channel, None)

    async def broadcast_event(
        self,
        channels: list[str],
        *,
        event_type: str,
        payload: Dict[str, Any],
        event_id: Optional[str] = None,
    ) -> str:
        self._sequence += 1
        eid = event_id or f"evt_{uuid.uuid4().hex[:16]}"
        envelope = {
            "event_id": eid,
            "event_type": event_type,
            "sequence": self._sequence,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        stale: list[tuple[str, WebSocket]] = []
        for channel in channels:
            for ws in list(self._channels.get(channel, set())):
                try:
                    await ws.send_json(envelope)
                except Exception:
                    stale.append((channel, ws))
        for channel, ws in stale:
            self.disconnect(channel, ws)
        return eid


ws_manager = WebSocketManager()

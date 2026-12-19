"""WebSocket-Broadcaster fuer Live-State-Machine-, Treffer- und Match-Updates."""

from __future__ import annotations

import datetime
from typing import Any, Literal

from fastapi import WebSocket

WsEventType = Literal["state", "hit", "match", "error"]


def build_ws_message(event_type: WsEventType, payload: dict[str, Any]) -> dict[str, Any]:
    """Erzeugt das einheitliche WebSocket-Envelope-Format."""
    return {
        "type": event_type,
        "timestamp_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "payload": payload,
    }


class LiveConnectionManager:
    """Verwaltet aktive WebSocket-Clients ohne globale Seiteneffekte."""

    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self._connections:
            self._connections.remove(websocket)

    async def broadcast(self, event_type: WsEventType, payload: dict[str, Any]) -> None:
        if not self._connections:
            return
        message = build_ws_message(event_type, payload)
        stale: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(ws)

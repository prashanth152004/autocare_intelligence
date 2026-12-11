"""Real-time telemetry broadcast hub for SSE & WebSocket subscribers."""

from __future__ import annotations

import asyncio
from collections import deque
from typing import Any, Deque, Dict, List, Set

from streaming.stream_processor import TelemetryStreamProcessor


class LiveTelemetryHub:
    def __init__(self, maxlen: int = 100) -> None:
        self.recent_events: Deque[Dict[str, Any]] = deque(maxlen=maxlen)
        self.subscribers: Set[asyncio.Queue] = set()
        self.processor = TelemetryStreamProcessor(on_processed=self._on_event_processed)

    def _on_event_processed(self, event: Dict[str, Any]) -> None:
        self.recent_events.appendleft(event)
        for q in list(self.subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self.subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subscribers.discard(q)


live_hub = LiveTelemetryHub()

"""In-memory pub/sub that feeds the officer console."""
from __future__ import annotations

import asyncio
from typing import Any


class Bus:
    def __init__(self) -> None:
        self.subs: set[asyncio.Queue] = set()

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self.subs.discard(q)

    def publish(self, evt: dict[str, Any]) -> None:
        for q in list(self.subs):
            try:
                q.put_nowait(evt)
            except asyncio.QueueFull:   # a stuck console never slows a call
                pass


bus = Bus()

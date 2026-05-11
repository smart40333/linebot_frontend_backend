"""In-memory unbound-LINE-user queue + WebSocket broadcaster.

The dashboard is a thin client that polls REST + listens on a single WebSocket.
When the bot sees a new unbound user (or when admin changes any state) we
broadcast a tiny event; the client decides which slice to refetch.
"""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict
from datetime import datetime, timedelta

from fastapi import WebSocket

log = logging.getLogger(__name__)


class _UnboundRing:
    """Bounded ordered dict of LINE userIds we've seen but not bound yet.

    Keeps at most N entries, expires older than TTL minutes, ordered by recency.
    """

    def __init__(self, max_size: int = 200, ttl_minutes: int = 180) -> None:
        self._items: "OrderedDict[str, dict]" = OrderedDict()
        self._max = max_size
        self._ttl = timedelta(minutes=ttl_minutes)

    def touch(self, line_id: str, display_name: str = "") -> None:
        now = datetime.now()
        cutoff = now - self._ttl
        # drop expired
        for lid in list(self._items.keys()):
            if self._items[lid]["last_seen_dt"] < cutoff:
                self._items.pop(lid, None)
        # upsert (move to front)
        self._items.pop(line_id, None)
        self._items[line_id] = {
            "line_id": line_id,
            "display_name": display_name or line_id[:12],
            "last_seen_dt": now,
            "last_seen": now.strftime("%H:%M:%S"),
        }
        # cap size
        while len(self._items) > self._max:
            self._items.popitem(last=False)

    def remove(self, line_id: str) -> None:
        self._items.pop(line_id, None)

    def clear(self) -> None:
        self._items.clear()

    def list(self) -> list[dict]:
        # newest first; strip the datetime field
        return [
            {k: v for k, v in row.items() if k != "last_seen_dt"}
            for row in reversed(self._items.values())
        ]

    def __len__(self) -> int:
        return len(self._items)


class _Broadcaster:
    def __init__(self) -> None:
        self._clients: list[WebSocket] = []
        self._lock = asyncio.Lock()

    async def add(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.append(ws)

    async def remove(self, ws: WebSocket) -> None:
        async with self._lock:
            if ws in self._clients:
                self._clients.remove(ws)

    async def broadcast(self, event: dict) -> None:
        async with self._lock:
            dead: list[WebSocket] = []
            for ws in self._clients:
                try:
                    await ws.send_json(event)
                except Exception:
                    dead.append(ws)
            for ws in dead:
                if ws in self._clients:
                    self._clients.remove(ws)

    @property
    def client_count(self) -> int:
        return len(self._clients)


unbound_ring = _UnboundRing()
broadcaster = _Broadcaster()

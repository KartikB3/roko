"""One shared HTTP client for every outside service."""
from __future__ import annotations

import asyncio
from typing import Optional

import httpx

_client: Optional[httpx.AsyncClient] = None
_loop: Optional[asyncio.AbstractEventLoop] = None


def client() -> httpx.AsyncClient:
    """The shared client, made again if the event loop changed (a client is tied to its loop)."""
    global _client, _loop
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if _client is None or _client.is_closed or (loop is not None and loop is not _loop):
        _client = httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=3.0),
                                    limits=httpx.Limits(max_connections=50, max_keepalive_connections=20))
        _loop = loop
    return _client


async def close() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None

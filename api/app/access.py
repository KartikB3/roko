"""Who may see what.

- Staff (the console, call records, takeover, the office side of a demo call) show the
  CONSOLE_PASSCODE, as an `x-roko-code` header or a `code` query parameter (WebSockets and
  download links cannot set headers).
- A caller may read their own call: the start response hands them a token signed for that
  call id, and nothing else.
- An office joining a call Roko placed gets a token signed for that office call.

With no CONSOLE_PASSCODE set, staff routes are open, for local development; /api/health says so.
"""
from __future__ import annotations

import hashlib
import hmac
from typing import Optional

from fastapi import HTTPException, Request, WebSocket

from .config import settings


def _given(req: Request | WebSocket) -> str:
    return req.headers.get("x-roko-code") or req.query_params.get("code") or ""


def locked() -> bool:
    return bool(settings.console_passcode)


def is_staff(req: Request | WebSocket) -> bool:
    if not locked():
        return True
    return hmac.compare_digest(_given(req).encode(), settings.console_passcode.encode())


def is_judge_code(code: Optional[str]) -> bool:
    code = (code or "").strip()
    if not code:
        return False
    for real in (settings.judge_code, settings.console_passcode):
        if real and hmac.compare_digest(code.encode(), real.encode()):
            return True
    return False


def token(kind: str, ident: str) -> str:
    """A short token that proves the holder was given access to one call or case."""
    mac = hmac.new(settings.access_secret.encode(), f"{kind}:{ident}".encode(), hashlib.sha256)
    return mac.hexdigest()[:24]


def has_token(req: Request | WebSocket, kind: str, ident: str) -> bool:
    t = req.query_params.get("token") or req.headers.get("x-roko-token") or ""
    return bool(t) and hmac.compare_digest(t.encode(), token(kind, ident).encode())


def require_staff(req: Request) -> None:
    if not is_staff(req):
        raise HTTPException(401, "console passcode needed")


def require_staff_or_token(req: Request, kind: str, ident: str) -> None:
    if not (is_staff(req) or has_token(req, kind, ident)):
        raise HTTPException(401, "not allowed")


_TOKEN_KEYS = {"token", "call_token", "case_token"}


def scrub(evt: dict) -> dict:
    """An event as it may be stored in a replay or published: no signed links or tokens.
    They're only useful while a call is live, and a published one would open that case."""
    out = {k: v for k, v in evt.items() if k not in _TOKEN_KEYS}
    if isinstance(out.get("join"), str):
        out["join"] = None
    return out

"""Hard spending caps per provider, on top of the daily cap in guard.py.

Each provider's spend is added up for the life of the data directory (not per day). Before
every paid request the caller checks ok(provider); once a provider reaches its cap, Roko
stops calling it and falls through to the next option it already has: Haiku → Gemini →
rules for understanding, browser speech for new web calls. Phone calls need server speech,
so the phone line refuses new calls politely instead.

The totals live in the SQLite database when one is attached (the API server), otherwise in
memory (scripts, tests). On Cloud Run the database is in /tmp, so a redeploy starts the
count again: the provider-side limits in each console are the backstop for that.
"""
from __future__ import annotations

import logging
from typing import Optional

from .config import settings

log = logging.getLogger("roko.budget")

PROVIDERS = ("anthropic", "gemini", "google")   # google = Cloud Text-to-Speech and Speech-to-Text

_db = None
_mem: dict[str, float] = {}
_warned: set[str] = set()


def attach(db) -> None:
    global _db
    _db = db


def cap(provider: str) -> float:
    return {"anthropic": settings.anthropic_cap_usd, "gemini": settings.gemini_cap_usd,
            "google": settings.google_cloud_cap_usd}[provider]


def spent(provider: str) -> float:
    if _db is not None:
        return _db.provider_spend(provider)
    return _mem.get(provider, 0.0)


def ok(provider: str) -> bool:
    if spent(provider) < cap(provider):
        return True
    if provider not in _warned:
        _warned.add(provider)
        log.warning("budget: %s reached its cap of $%.2f; no more requests to it", provider, cap(provider))
    return False


def add(provider: str, usd: float) -> None:
    if usd <= 0:
        return
    if _db is not None:
        _db.add_provider_spend(provider, usd)
    else:
        _mem[provider] = _mem.get(provider, 0.0) + usd


def phone_blocked() -> Optional[str]:
    """The provider whose cap stops new phone calls, if any (phone calls need server speech)."""
    if settings.gemini_api_key and not ok("gemini"):
        return "gemini"
    if settings.google_tts_api_key and not ok("google"):
        return "google"
    return None


def report() -> dict:
    return {p: {"spent_usd": round(spent(p), 4), "cap_usd": cap(p)} for p in PROVIDERS}

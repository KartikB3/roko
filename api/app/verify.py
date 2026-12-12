"""One-time codes before "Call me" rings a phone (Twilio Verify).

Judges with the judge code skip this. Anyone else must prove the phone is theirs: Twilio
Verify sends a code (a voice call by default, which works on the same route as Roko's own
calls; SMS as the other choice), and only after the right code does Roko ring that number.
So nobody can use Roko to call a stranger.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

from . import http
from .config import settings

log = logging.getLogger("roko.verify")
BASE = "https://verify.twilio.com/v2"
APPROVED: dict[str, float] = {}          # phone -> until when a passed check lets it be called
_service: Optional[str] = None


def ready() -> bool:
    return settings.has_twilio


def _auth() -> tuple[str, str]:
    return settings.twilio_account_sid, settings.twilio_auth_token


async def service_sid() -> str:
    """TWILIO_VERIFY_SID if set; otherwise the account's "Roko" Verify service, made once."""
    global _service
    if settings.twilio_verify_sid:
        return settings.twilio_verify_sid
    if _service:
        return _service
    r = await http.client().get(f"{BASE}/Services", params={"PageSize": 50}, auth=_auth(), timeout=10)
    r.raise_for_status()
    for s in r.json().get("services", []):
        if s.get("friendly_name") == "Roko":
            _service = s["sid"]
            return _service
    r = await http.client().post(f"{BASE}/Services", data={"FriendlyName": "Roko", "CodeLength": "6"}, auth=_auth(), timeout=10)
    r.raise_for_status()
    _service = r.json()["sid"]
    log.info("made the Verify service")
    return _service


async def send(phone: str, channel: str = "call") -> str:
    """Send a code to the phone. Returns the channel used."""
    from . import phonebudget
    channel = channel if channel in ("call", "sms") else "call"
    await phonebudget.reserve("otp", "otp-" + str(int(time.time() * 1000)))   # raises OverBudget
    sid = await service_sid()
    r = await http.client().post(f"{BASE}/Services/{sid}/Verifications",
                                 data={"To": phone, "Channel": channel, "Locale": "en"}, auth=_auth(), timeout=10)
    r.raise_for_status()
    return channel


async def check(phone: str, code: str) -> bool:
    """True when the code is right; the phone may then be called for the next 15 minutes."""
    if until := APPROVED.get(phone):
        if until > time.time():
            return True
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(code) < 4:
        return False
    sid = await service_sid()
    r = await http.client().post(f"{BASE}/Services/{sid}/VerificationCheck", data={"To": phone, "Code": code},
                                 auth=_auth(), timeout=10)
    if r.status_code == 404:        # expired, used up, or never sent
        return False
    r.raise_for_status()
    if r.json().get("status") == "approved":
        APPROVED[phone] = time.time() + 15 * 60
        return True
    return False

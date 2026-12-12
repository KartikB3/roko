"""Joining real phone calls, then stepping out.

Three cases, all on Twilio legs only:
- the family member agrees to come on: Roko moves both calls into one conference;
- an office will only speak to the person: the same, person and office in one call;
- a caller asks for a human (or an officer takes over): the call is transferred to
  HANDOFF_NUMBER, and that phone first hears a short summary (a whisper), so the caller
  doesn't have to repeat anything.

Roko never stays on a joined call and never speaks for anyone on it. On browser calls
nothing is joined; the flows say so honestly instead.
"""
from __future__ import annotations

import logging
import secrets
import time
from typing import Optional
from xml.sax.saxutils import escape

from .config import settings
from . import http

log = logging.getLogger("roko.bridge")

VOICE = {"hi": ("Google.hi-IN-Standard-A", "hi-IN"), "en": ("Google.en-IN-Standard-A", "en-IN"),
         "mr": ("Google.mr-IN-Standard-A", "mr-IN"), "kn": ("Google.kn-IN-Standard-A", "kn-IN"),
         "te": ("Google.te-IN-Standard-A", "te-IN")}
# What the human hears before the caller is put through: id -> (expiry, text, lang)
WHISPERS: dict[str, tuple[float, str, str]] = {}


def ready() -> bool:
    return settings.has_twilio and bool(settings.twilio_number)


def say_xml(text: str, lang: str) -> str:
    voice, code = VOICE.get(lang, VOICE["hi"])
    return f'<Say voice="{voice}" language="{code}">{escape(text)}</Say>'


def room_twiml(room: str) -> str:
    # Two people, one room: when either leaves, the call ends for both. No beeps, no music.
    return (f'<Response><Dial><Conference beep="false" waitUrl="" startConferenceOnEnter="true" '
            f'endConferenceOnExit="true">{escape(room)}</Conference></Dial></Response>')


def transfer_twiml(to: str, whisper_id: str, lang: str) -> str:
    url = f"{settings.public_base_url}/twilio/whisper?w={whisper_id}"
    sorry = {"hi": "माफ़ कीजिए, अभी कोई फ़ोन नहीं उठा पाया। आपकी बात सेव है। असली धोखाधड़ी हो तो 1930 पर कॉल कीजिए।",
             "en": "Sorry, nobody could pick up right now. What you said is saved. If this is a real fraud, call 1930.",
             "mr": "माफ करा, आत्ता कोणी फोन उचलू शकलं नाही. तुमचं बोलणं सेव्ह आहे. खरी फसवणूक असेल तर 1930 वर फोन करा.",
             "kn": "ಕ್ಷಮಿಸಿ, ಈಗ ಯಾರೂ ಫೋನ್ ಎತ್ತಲಿಲ್ಲ. ನೀವು ಹೇಳಿದ್ದು ಉಳಿಸಲಾಗಿದೆ. ನಿಜವಾದ ಮೋಸ ಆಗಿದ್ದರೆ 1930 ಗೆ ಕರೆ ಮಾಡಿ.",
             "te": "క్షమించండి, ఇప్పుడు ఎవరూ ఫోన్ ఎత్తలేదు. మీరు చెప్పింది సేవ్ అయింది. నిజమైన మోసం అయితే 1930 కి కాల్ చేయండి."}
    return (f'<Response><Dial timeout="25" callerId="{escape(settings.twilio_number)}">'
            f'<Number url="{escape(url)}">{escape(to)}</Number></Dial>'
            f'{say_xml(sorry.get(lang, sorry["hi"]), lang)}</Response>')


async def _redirect(sid: str, twiml: str) -> None:
    r = await http.client().post(
        f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls/{sid}.json",
        data={"Twiml": twiml}, auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=10)
    r.raise_for_status()


async def join(room: str, sids: list[str]) -> bool:
    """Move live calls into one conference. Both must still be connected."""
    if not ready() or len([s for s in sids if s]) < 2:
        return False
    try:
        for sid in sids:
            await _redirect(sid, room_twiml(room))
        log.info("joined %d calls in %s", len(sids), room)
        return True
    except Exception as e:
        log.warning("join failed: %r", e)
        return False


async def transfer(sid: str, summary: str, lang: str) -> bool:
    """Put the caller through to HANDOFF_NUMBER; that phone hears the summary first."""
    from .outcall.dialer import NEVER
    to = settings.handoff_number
    digits = "".join(ch for ch in (to or "") if ch.isdigit())
    if not (ready() and sid and to) or digits in NEVER or len(digits) < 10:
        return False
    from . import phonebudget
    try:
        await phonebudget.reserve("callme", "ho-" + secrets.token_hex(5))   # the person on duty's leg
    except phonebudget.OverBudget:
        return False
    wid = secrets.token_urlsafe(12)
    WHISPERS[wid] = (time.time() + 600, summary, "en")
    try:
        await _redirect(sid, transfer_twiml(to, wid, lang))
        return True
    except Exception as e:
        log.warning("transfer failed: %r", e)
        WHISPERS.pop(wid, None)
        return False


def whisper(wid: str) -> Optional[str]:
    exp, text, lang = WHISPERS.get(wid, (0, "", "en"))
    if exp < time.time():
        return None
    return f"<Response>{say_xml('Roko hand-over. ' + text + ' Putting the caller through now.', lang)}</Response>"

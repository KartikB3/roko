"""The phone channel: Twilio calls the webhook, then streams 8 kHz mu-law audio both ways
over a WebSocket (Media Streams). Roko detects turns itself, stops talking the moment the
caller talks over it (a "clear" message), and ends the call by closing the stream."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import re
import logging
import secrets
import time
from typing import Optional
from xml.sax.saxutils import escape

from fastapi import Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from . import budget
from .config import settings
from .db import DB
from .session import CallSession
from .speech.audio import VAD, ulaw_to_pcm16, wav_bytes

log = logging.getLogger("roko.twilio")
# A stream token is good for one stream, two minutes: (expiry, caller, extras for "Call me").
_tokens: dict[str, tuple[float, str, dict]] = {}
# "Call me" requests, by reference: status, then the call and case once the stream starts.
CALLME: dict[str, dict] = {}


def _valid_signature(url: str, params: dict, signature: str) -> bool:
    data = url + "".join(k + params[k] for k in sorted(params))
    digest = hmac.new(settings.twilio_auth_token.encode(), data.encode(), hashlib.sha1).digest()
    return hmac.compare_digest(base64.b64encode(digest).decode(), signature or "")


def _twiml(body: str) -> Response:
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>', media_type="application/xml")


async def voice_webhook(request: Request, db: DB) -> Response:
    form = dict((await request.form()).items())
    if settings.twilio_auth_token:
        url = f"{settings.public_base_url}/twilio/voice"
        if not _valid_signature(url, {k: str(v) for k, v in form.items()}, request.headers.get("X-Twilio-Signature", "")):
            log.warning("rejected Twilio webhook with a bad signature")
            return Response(status_code=403)
    if not settings.inbound_calls:
        # Roko only calls out. A refused call isn't answered, so it costs nothing.
        return _twiml('<Reject reason="busy"/>')
    if db.spend_today() >= settings.daily_spend_cap_usd or budget.phone_blocked():
        return _twiml("<Say>Sorry, the Roko demo line has reached today's limit. Please try again tomorrow.</Say><Hangup/>")
    from . import phonebudget
    try:
        await phonebudget.reserve("inbound", "in-" + str(form.get("CallSid", secrets.token_hex(6))))
    except phonebudget.OverBudget:
        return _twiml('<Reject reason="busy"/>')
    token = secrets.token_urlsafe(18)
    caller = str(form.get("From", ""))
    _tokens[token] = (time.time() + 120, caller, {})
    stream = settings.public_base_url.replace("https://", "wss://").replace("http://", "ws://") + "/twilio/stream"
    return _twiml(f'<Connect><Stream url="{escape(stream)}">'
                  f'<Parameter name="token" value="{token}"/><Parameter name="from" value="{escape(caller)}"/>'
                  f'</Stream></Connect>')


MOBILE_IN = re.compile(r"^\+91[6-9]\d{9}$")


async def missed_webhook(request: Request) -> Response:
    """A missed call to the missed-call number. Always refused unanswered (<Reject> first: Twilio doesn't
    answer and doesn't bill it). Then, for a +91 mobile and at most once a number a day, Roko rings back
    and asks first whether they just gave a missed call; nothing happens before a yes."""
    form = dict((await request.form()).items())
    if settings.twilio_auth_token:
        url = f"{settings.public_base_url}/twilio/missed"
        if not _valid_signature(url, {k: str(v) for k, v in form.items()}, request.headers.get("X-Twilio-Signature", "")):
            log.warning("rejected missed-call webhook with a bad signature")
            return Response(status_code=403)
    caller = str(form.get("From", ""))
    if settings.missed_calls and MOBILE_IN.match(caller):
        from .help import cases as C
        day = C.now_ist().strftime("%Y-%m-%d")
        key = "missed:" + caller
        if C.count_outcall(key, day) < settings.missed_per_day and not budget.phone_blocked():
            C.add_outcall(key, day)
            asyncio.create_task(_ring_back(caller))
        else:
            log.info("missed call: already rung back today, or calls are paused")
    return _twiml('<Reject reason="busy"/>')


async def _ring_back(caller: str) -> None:
    await asyncio.sleep(settings.missed_delay_s)
    try:
        await call_me(caller, language="hi", missed=True)
    except Exception as e:      # over budget, or Twilio refused: nothing was dialled
        log.warning("missed-call ring-back not placed: %s", repr(e)[:160])


async def media_stream(ws: WebSocket) -> None:
    await ws.accept()
    stream_sid: Optional[str] = None
    session: Optional[CallSession] = None
    vad = VAD()
    marks: set[str] = set()
    send_lock = asyncio.Lock()
    closing = asyncio.Event()
    dtmf = ""

    async def send(obj: dict) -> None:
        async with send_lock:
            await ws.send_text(json.dumps(obj))

    async def play(audio: bytes, mark: str) -> None:
        for i in range(0, len(audio), 8000):   # 1 s per message; Twilio buffers and paces playback
            await send({"event": "media", "streamSid": stream_sid,
                        "media": {"payload": base64.b64encode(audio[i:i + 8000]).decode()}})
        marks.add(mark)
        await send({"event": "mark", "streamSid": stream_sid, "mark": {"name": mark}})

    async def on_end() -> None:
        closing.set()
        asyncio.create_task(_close_later(15))

    async def _close_later(delay: float) -> None:
        await asyncio.sleep(delay)
        try:
            await ws.close()
        except Exception:
            pass

    try:
        while True:
            msg = json.loads(await ws.receive_text())
            ev = msg.get("event")
            if ev == "start":
                start = msg["start"]
                stream_sid = start["streamSid"]
                params = start.get("customParameters", {})
                exp, caller, extra = _tokens.pop(params.get("token", ""), (0, "", {}))
                if exp < time.time():
                    log.warning("stream with an unknown or expired token")
                    await ws.close()
                    return
                session = CallSession(call_id=f"ph-{start.get('callSid', secrets.token_hex(6))[-10:]}", channel="phone",
                                      msisdn=caller or params.get("from"), audio_format="ulaw8k", play=play,
                                      language=extra.get("language", "hi"),
                                      visitor=extra.get("visitor"), shield_name=extra.get("name", ""),
                                      flow_kind="shield" if extra.get("shield") else
                                      "help" if (extra.get("callme") or settings.phone_flow == "help") else "report")
                session.on_end = on_end
                session.call_sid = start.get("callSid")
                if session.case:
                    # Call me came after a one-time code (or the judge code): real numbers, incl. ones the
                    # person gives. A call into Roko's number: only the checked directory.
                    # A missed-call ring-back proves only that someone called from the number: directory only.
                    session.case.details["live"] = "all" if extra.get("callme") and not extra.get("missed") else "offices"
                    if extra.get("missed"):
                        session.case.details["missed_call"] = True
                    if settings.stage_office_phone and (extra.get("missed") or not extra.get("callme")):
                        # On stage: the bank and the relative are played on a team member's phone, never dialled for real.
                        session.case.details["demo_office_phone"] = settings.stage_office_phone
                if session.case and extra.get("callme") and extra.get("language", "hi") != "hi":
                    # The person picked this language: keep it, don't follow the transcriber's guesses.
                    session.case.details["lang_locked"] = True
                if extra.get("office_browser") and session.case:
                    session.case.details["office_browser"] = True   # the office side is played on /office
                if extra.get("office_phone") and session.case:
                    session.case.details["demo_office_phone"] = extra["office_phone"]
                ref = extra.get("ref")
                if ref and ref in CALLME:
                    CALLME[ref].update({"status": "in-progress", "call_id": session.call_id,
                                        "case_id": session.case.id if session.case else None})
                await session.start()
            elif ev == "media" and session:
                frame = base64.b64decode(msg["media"]["payload"])
                result = vad.feed(frame, roko_speaking=session.speaking)
                if result == "start":
                    session.activity()
                    if session.speaking and not closing.is_set() and session.kind != "shield":
                        await send({"event": "clear", "streamSid": stream_sid})
                        marks.clear()
                        await session.barge_in()
                elif result == "end":
                    utterance = vad.take()
                    if len(utterance) >= 160 * 12 and not session.flow.ended:   # ignore blips under ~0.25 s
                        wav = wav_bytes(ulaw_to_pcm16(utterance), 8000)
                        asyncio.create_task(session.on_audio(wav, "audio/wav", 8000))
            elif ev == "mark" and session:
                marks.discard(msg.get("mark", {}).get("name", ""))
                if not marks:
                    session.playback_done()
                    if closing.is_set():
                        await asyncio.sleep(0.4)
                        await ws.close()
                        return
            elif ev == "dtmf" and session:
                digit = msg.get("dtmf", {}).get("digit", "")
                if digit == "#":
                    if dtmf:
                        asyncio.create_task(session.on_dtmf(dtmf))
                    dtmf = ""
                else:
                    dtmf += digit
            elif ev == "stop":
                break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        log.exception("media stream error: %s", e)
    finally:
        if session and not session.flow.ended:
            await session.hangup()


# ---------- "Call me": Roko rings the person ----------

def _stream_twiml(token: str, caller: str) -> str:
    stream = settings.public_base_url.replace("https://", "wss://").replace("http://", "ws://") + "/twilio/stream"
    return (f'<Response><Connect><Stream url="{escape(stream)}">'
            f'<Parameter name="token" value="{token}"/><Parameter name="from" value="{escape(caller)}"/>'
            f'</Stream></Connect></Response>')


async def call_me(phone_e164: str, *, language: str = "hi", office_phone: Optional[str] = None,
                  office_browser: bool = False, shield: bool = False, name: str = "", visitor: Optional[str] = None,
                  missed: bool = False) -> str:
    """Ring the person's phone; when they answer, the help line starts. Returns a reference."""
    from .http import client
    from . import phonebudget
    ref = "cm-" + secrets.token_hex(5)
    await phonebudget.reserve("callme", ref)       # raises OverBudget: nothing is dialled
    token = secrets.token_urlsafe(18)
    # Twilio may take up to a minute to connect the stream after the person answers.
    _tokens[token] = (time.time() + 180, phone_e164,
                      {"callme": True, "ref": ref, "language": language, "office_phone": office_phone, "office_browser": office_browser,
                       "shield": shield, "name": name, "visitor": visitor, "missed": missed})
    CALLME[ref] = {"status": "queued", "call_id": None, "case_id": None, "created": time.time()}
    data = {"To": phone_e164, "From": settings.twilio_number, "Twiml": _stream_twiml(token, phone_e164),
            "StatusCallback": f"{settings.public_base_url}/twilio/callme-status?ref={ref}",
            "StatusCallbackEvent": ["initiated", "ringing", "answered", "completed"], "Timeout": "30",
            "TimeLimit": str(phonebudget.limit_s("callme"))}
    try:
        r = await client().post(f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json",
                                data=data, auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=10)
        r.raise_for_status()
    except Exception:
        phonebudget.release(ref)
        CALLME.pop(ref, None)
        raise
    CALLME[ref]["status"] = "ringing"
    CALLME[ref]["sid"] = r.json().get("sid")
    return ref


async def callme_status(request: Request) -> Response:
    form = dict((await request.form()).items())
    if settings.twilio_auth_token:
        url = f"{settings.public_base_url}/twilio/callme-status?{request.url.query}"
        if not _valid_signature(url, {k: str(v) for k, v in form.items()}, request.headers.get("X-Twilio-Signature", "")):
            return Response(status_code=403)
    ref = request.query_params.get("ref", "")
    if str(form.get("CallStatus", "")) in ("completed", "busy", "no-answer", "failed", "canceled"):
        from . import phonebudget
        phonebudget.settle(ref, form.get("CallDuration") or 0)
    if ref in CALLME:
        status = str(form.get("CallStatus", ""))
        if status and not (CALLME[ref].get("call_id") and status in ("ringing", "initiated")):
            CALLME[ref]["status"] = status
    return Response(status_code=204)


async def whisper(request: Request) -> Response:
    """What the hand-over phone hears before the caller is put through."""
    from . import bridge
    form = dict((await request.form()).items())
    if settings.twilio_auth_token:
        url = f"{settings.public_base_url}/twilio/whisper?{request.url.query}"
        if not _valid_signature(url, {k: str(v) for k, v in form.items()}, request.headers.get("X-Twilio-Signature", "")):
            return Response(status_code=403)
    xml = bridge.whisper(request.query_params.get("w", ""))
    if not xml:
        return _twiml("")
    return Response(f'<?xml version="1.0" encoding="UTF-8"?>{xml}', media_type="application/xml")

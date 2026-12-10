"""The phone channel: Twilio calls the webhook, then streams 8 kHz mu-law audio both ways
over a WebSocket (Media Streams). Roko detects turns itself, stops talking the moment the
caller talks over it (a "clear" message), and ends the call by closing the stream."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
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
_tokens: dict[str, tuple[float, str]] = {}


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
    if db.spend_today() >= settings.daily_spend_cap_usd or budget.phone_blocked():
        return _twiml("<Say>Sorry, the Roko demo line has reached today's limit. Please try again tomorrow.</Say><Hangup/>")
    token = secrets.token_urlsafe(18)
    caller = str(form.get("From", ""))
    _tokens[token] = (time.time() + 120, caller)
    stream = settings.public_base_url.replace("https://", "wss://").replace("http://", "ws://") + "/twilio/stream"
    return _twiml(f'<Connect><Stream url="{escape(stream)}">'
                  f'<Parameter name="token" value="{token}"/><Parameter name="from" value="{escape(caller)}"/>'
                  f'</Stream></Connect>')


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
                exp, caller = _tokens.pop(params.get("token", ""), (0, ""))
                if exp < time.time():
                    log.warning("stream with an unknown or expired token")
                    await ws.close()
                    return
                session = CallSession(call_id=f"ph-{start.get('callSid', secrets.token_hex(6))[-10:]}", channel="phone",
                                      msisdn=caller or params.get("from"), audio_format="ulaw8k", play=play,
                                      flow_kind="help" if settings.phone_flow == "help" else "report")
                session.on_end = on_end
                await session.start()
            elif ev == "media" and session:
                frame = base64.b64decode(msg["media"]["payload"])
                result = vad.feed(frame, roko_speaking=session.speaking)
                if result == "start":
                    session.activity()
                    if session.speaking and not closing.is_set():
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

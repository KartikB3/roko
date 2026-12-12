"""The two ways the other side of an office call can be connected.

browser: the demo office page (/office) joins over a WebSocket with the call's signed token
         (or the console passcode), presses Answer, and replies by voice or text.
phone:   Twilio dials the number and streams 8 kHz mu-law both ways (Media Streams), the
         same protocol as the help line itself.
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
from typing import Optional

from fastapi import Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from .. import access
from ..speech.audio import VAD
from .office import OFFICE_CALLS, OfficeCall

log = logging.getLogger("roko.legs")


def allowed(req: Request | WebSocket, oc_id: str) -> bool:
    """The signed join link always works; the console passcode works once one is set."""
    return access.has_token(req, "office", oc_id) or (access.locked() and access.is_staff(req))


async def browser_leg(ws: WebSocket, oc_id: str) -> None:
    await ws.accept()
    oc: Optional[OfficeCall] = OFFICE_CALLS.get(oc_id)
    if not oc or not allowed(ws, oc_id):
        await ws.send_json({"type": "error", "message": "This call has ended or the link is not valid."})
        await ws.close()
        return
    lock = asyncio.Lock()

    async def send(evt: dict) -> None:
        async with lock:
            await ws.send_json(evt)

    async def close() -> None:
        try:
            await ws.close()
        except Exception:
            pass

    oc.send = send
    oc.hangup_leg = close
    await send({"type": "office_call", "call": oc.public()})
    try:
        while True:
            msg = await ws.receive_json()
            kind = msg.get("type")
            if kind == "answer":
                asyncio.create_task(oc.answer())
            elif kind == "utterance":
                asyncio.create_task(oc.on_text(str(msg.get("text", ""))[:1000], source=msg.get("source", "typed")))
            elif kind == "audio":
                data = base64.b64decode(msg.get("data", ""))[: 8_000_000]
                asyncio.create_task(oc.on_audio(data, msg.get("mime", "audio/wav"), int(msg.get("rate", 16000))))
            elif kind == "playback_done":
                oc.speaking = False
            elif kind == "hangup":
                await oc.hung_up()
                break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        log.warning("office ws error: %s", e)
    finally:
        if oc.send is send:
            oc.send = None
        if not oc.ended and oc.state != "RINGING":
            await oc.hung_up()


async def phone_stream(ws: WebSocket) -> None:
    """Twilio Media Streams for a call Roko placed."""
    await ws.accept()
    oc: Optional[OfficeCall] = None
    stream_sid: Optional[str] = None
    vad = VAD()
    marks: set[str] = set()
    send_lock = asyncio.Lock()

    async def send(obj: dict) -> None:
        async with send_lock:
            await ws.send_text(json.dumps(obj))

    async def play(audio: bytes, mark: str) -> None:
        for i in range(0, len(audio), 8000):
            await send({"event": "media", "streamSid": stream_sid,
                        "media": {"payload": base64.b64encode(audio[i:i + 8000]).decode()}})
        marks.add(mark)
        await send({"event": "mark", "streamSid": stream_sid, "mark": {"name": mark}})

    async def close() -> None:
        await asyncio.sleep(4)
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
                oc_id = params.get("oc", "")
                oc = OFFICE_CALLS.get(oc_id)
                if not oc or not access.token("office", oc_id) == params.get("token"):
                    log.warning("office stream with an unknown call or bad token")
                    await ws.close()
                    return
                oc.audio_format = "ulaw8k"
                oc.play = play
                oc.leg = "phone"
                oc.hangup_leg = close
                if params.get("resume") == "1":
                    oc.reconnecting = False      # back from playing key tones: carry on listening to the menu
                else:
                    asyncio.create_task(oc.answer())
            elif ev == "media" and oc:
                frame = base64.b64decode(msg["media"]["payload"])
                r = vad.feed(frame, roko_speaking=oc.speaking)
                if r == "start" and oc.speaking:
                    await send({"event": "clear", "streamSid": stream_sid})
                    marks.clear()
                    oc.speaking = False
                elif r == "end":
                    utt = vad.take()
                    if len(utt) >= 160 * 12 and not oc.ended:
                        asyncio.create_task(oc.on_phone_audio(utt))
            elif ev == "mark" and oc:
                marks.discard(msg.get("mark", {}).get("name", ""))
                if not marks:
                    oc.speaking = False
            elif ev == "stop":
                break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        log.exception("office stream error: %s", e)
    finally:
        if oc and not oc.ended and not oc.reconnecting:
            await oc.hung_up()


async def amd_webhook(request: Request) -> Response:
    """Twilio's answering-machine detection result for an employer or family call."""
    oc_id = request.query_params.get("oc", "")
    oc = OFFICE_CALLS.get(oc_id)
    if oc and access.has_token(request, "office", oc_id):
        form = dict((await request.form()).items())
        if str(form.get("AnsweredBy", "")) in ("machine_start", "fax"):
            await oc.machine_answered()
    return Response(status_code=204)


async def status_webhook(request: Request) -> Response:
    """Twilio reports how a placed call ended: no answer, busy, failed or completed."""
    oc_id = request.query_params.get("oc", "")
    oc = OFFICE_CALLS.get(oc_id)
    if oc and access.has_token(request, "office", oc_id):
        form = dict((await request.form()).items())
        status = str(form.get("CallStatus", ""))
        if status in ("completed", "no-answer", "busy", "failed", "canceled"):
            from .. import phonebudget
            phonebudget.settle(oc_id, form.get("CallDuration") or 0)
        if status in ("no-answer", "busy", "failed", "canceled") or (status == "completed" and oc.state == "RINGING"):
            await oc.hung_up()
    return Response(status_code=204)

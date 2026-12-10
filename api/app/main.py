"""Roko API: browser and phone channels, the officer console feed, call records and health."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import time
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from . import access, budget, directory
from . import session as S
from . import twilio
from .help import cases as help_cases
from .help import followup
from .outcall import legs
from .outcall.office import OFFICE_CALLS, ringing
from .bus import bus
from .config import settings
from .db import DB
from .govclient import GovClient
from .guard import Guard
from .http import close as close_http
from .speech import tts

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("roko")
VERSION = "1.0.0"

db: DB
guard: Guard
gov: GovClient
_created: dict[str, dict] = {}   # call_id -> options, from POST /api/calls until the WebSocket opens


@asynccontextmanager
async def lifespan(app: FastAPI):
    global db, guard, gov
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    db = DB(settings.data_dir / "roko.db")
    guard = Guard(db)
    budget.attach(db)
    gov = GovClient(settings.govmock_url)
    S.init(db, gov)
    followup.init(gov)
    if settings.has_tts:
        asyncio.create_task(tts.prewarm(("mp3", "ulaw8k") if settings.has_twilio else ("mp3",)))
    log.info("Roko API up. Keys missing: %s", ", ".join(settings.missing_keys()) or "none")
    yield
    await close_http()


app = FastAPI(title="Roko API", version=VERSION, lifespan=lifespan)
origins = [o.strip() for o in settings.allowed_origins.split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins or ["*"], allow_methods=["*"], allow_headers=["*"])


def client_ip(request: Request | WebSocket) -> Optional[str]:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else None


def mode() -> str:
    if settings.has_stt and settings.has_nlu and settings.has_tts:
        return "full"
    if settings.has_stt or settings.has_nlu or settings.has_tts:
        return "partial"
    return "no-key"


@app.get("/api/health")
async def health(request: Request, visitor: Optional[str] = None) -> dict:
    paid = settings.has_stt or settings.has_tts or settings.has_nlu
    return {
        "ok": True,
        "version": VERSION,
        "mode": mode(),
        "providers": {
            "stt": {"live": settings.has_stt, "chain": (
                (["wispr"] if settings.wispr_api_key else [])
                + ([settings.stt_model, settings.stt_fallback_model] if settings.gemini_api_key else [])
                + (["cloud-speech"] if settings.google_tts_api_key else [])) if settings.has_stt else ["browser (Web Speech API)"]},
            "nlu": {"live": settings.has_nlu, "chain": ([settings.nlu_model] if settings.anthropic_api_key else [])
                    + ([settings.nlu_fallback_model] if settings.gemini_api_key else []) + ["rules"]},
            "tts": {"live": settings.has_tts, "chain": [settings.tts_voice, settings.tts_fallback_voice] if settings.has_tts
                    else ["browser (speechSynthesis)"]},
            "phone": {"live": settings.has_twilio},
        },
        "keys_missing": settings.missing_keys(),
        "spend_today_usd": round(db.spend_today(), 4),
        "spend_cap_usd": settings.daily_spend_cap_usd,
        "provider_spend": budget.report(),
        "calls_left_today": guard.calls_left(client_ip(request), visitor) if paid else None,
        "console_locked": access.locked(),
        "max_call_seconds": settings.max_call_seconds,
        "govmock": "remote" if settings.govmock_url else "in-process",
        "outcall_mode": settings.outcall_mode,
        "office_leg": "phone" if (settings.has_twilio and settings.has_tts and settings.office_test_number) else "browser",
        "live_calls": sum(1 for s in S.SESSIONS.values() if not s.flow.ended),
    }


class StartCall(BaseModel):
    visitor_id: Optional[str] = None
    mode: str = "voice"             # voice | text
    language: str = "hi"
    code: Optional[str] = None      # judge code: lifts the per-visitor limit
    flow: str = "report"            # report (the 1930-style complaint) | help (Roko calls the office for you)


@app.post("/api/calls")
async def start_call(body: StartCall, request: Request) -> JSONResponse:
    paid = settings.has_stt or settings.has_tts or settings.has_nlu
    judge = access.is_judge_code(body.code)
    ok, reason = guard.check(client_ip(request), body.visitor_id, paid, judge=judge)
    if not ok:
        return JSONResponse({"ok": False, "reason": reason, "message": "Live calls are used up for today. Watch a recorded call instead."},
                            status_code=429)
    if paid and not judge:
        guard.record(client_ip(request), body.visitor_id)
    call_id = "web-" + secrets.token_hex(5)
    stt_mode = "server" if (settings.has_stt and body.mode == "voice") else ("browser" if body.mode == "voice" else "text")
    _created[call_id] = {"at": time.time(), "visitor": body.visitor_id, "mode": body.mode, "stt": stt_mode,
                         "language": body.language if body.language in ("hi", "en", "mr") else "hi",
                         "flow": "help" if body.flow == "help" else "report"}
    return JSONResponse({"ok": True, "call_id": call_id, "ws_path": f"/ws/call/{call_id}", "stt": stt_mode,
                         "tts": "server" if settings.has_tts else "browser", "nlu": S.CallSession.nlu_name(),
                         "max_call_seconds": settings.max_call_seconds,
                         "token": access.token("call", call_id),
                         "simulated_msisdn": "+91 98123 45678"})


@app.websocket("/ws/call/{call_id}")
async def call_ws(ws: WebSocket, call_id: str) -> None:
    opts = _created.pop(call_id, None)
    await ws.accept()
    if not opts or time.time() - opts["at"] > 120:
        await ws.send_json({"type": "error", "message": "Unknown or expired call. Start a new one."})
        await ws.close()
        return
    lock = asyncio.Lock()

    async def send(evt: dict) -> None:
        async with lock:
            await ws.send_json(evt)

    sess = S.CallSession(call_id=call_id, channel="web", language=opts["language"], visitor=opts["visitor"],
                         msisdn="+919812345678", stt_mode=opts["stt"], silence=opts["mode"] == "voice", send=send,
                         flow_kind=opts.get("flow", "report"))
    tasks: set[asyncio.Task] = set()

    def done(t: asyncio.Task) -> None:
        tasks.discard(t)
        if not t.cancelled() and t.exception():
            log.error("call %s: a turn failed: %r", call_id, t.exception())

    def spawn(coro) -> None:
        t = asyncio.create_task(coro)
        tasks.add(t)
        t.add_done_callback(done)

    try:
        await sess.start()
        while True:
            msg = await ws.receive_json()
            kind = msg.get("type")
            if kind == "utterance":
                spawn(sess.on_text(str(msg.get("text", ""))[:2000], source=msg.get("source", "typed"),
                                   language=msg.get("language"), confidence=msg.get("confidence")))
            elif kind == "audio":
                import base64
                data = base64.b64decode(msg.get("data", ""))[: 8_000_000]
                spawn(sess.on_audio(data, msg.get("mime", "audio/wav"), int(msg.get("rate", 16000))))
            elif kind == "dtmf":
                spawn(sess.on_dtmf(re.sub(r"[^0-9]", "", str(msg.get("digits", "")))))
            elif kind == "barge_in":
                await sess.barge_in()
            elif kind == "playback_done":
                sess.playback_done()
            elif kind == "speech_start":
                sess.activity()
            elif kind == "hangup":
                await sess.hangup()
                break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        log.warning("call ws error: %s", e)
    finally:
        for t in list(tasks):
            try:
                await asyncio.wait_for(t, timeout=10)
            except Exception:
                pass
        if not sess.flow.ended:
            await sess.hangup()
        try:
            await ws.close()
        except Exception:
            pass


@app.websocket("/ws/console")
async def console_ws(ws: WebSocket) -> None:
    await ws.accept()
    if not access.is_staff(ws):
        await ws.send_json({"type": "error", "message": "Console passcode needed."})
        await ws.close(code=4401)
        return
    q = bus.subscribe()
    try:
        await ws.send_json({"type": "snapshot", "calls": [s.snapshot() for s in S.SESSIONS.values()]})
        while True:
            evt = await q.get()
            await ws.send_json(evt)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        bus.unsubscribe(q)


@app.get("/api/calls")
async def list_calls(request: Request, limit: int = 30) -> dict:
    access.require_staff(request)
    return {"calls": db.calls(min(limit, 200))}


def _find(call_id: str) -> dict:
    if call_id in S.SESSIONS:
        return S.SESSIONS[call_id].snapshot()
    rec = db.call(call_id)
    if not rec:
        raise HTTPException(404, "call not found")
    rec["events"] = db.events(call_id)
    return rec


@app.get("/api/calls/{call_id}")
async def get_call(call_id: str, request: Request) -> dict:
    access.require_staff_or_token(request, "call", call_id)
    return _find(call_id)


@app.get("/api/calls/{call_id}/export")
async def export_call(call_id: str, request: Request) -> Response:
    access.require_staff_or_token(request, "call", call_id)
    rec = _find(call_id)
    case = {"exported_by": "Roko prototype", "simulated_systems": True, "call_id": call_id,
            "complaint": rec.get("complaint"),
            "transcript": [{"t": e["t"], "who": e.get("who"), "text": e.get("text"), "gloss": e.get("gloss")}
                           for e in rec.get("events", []) if e["type"] in ("say", "caption")],
            "decisions": [{"t": e["t"], "text": e["text"]} for e in rec.get("events", []) if e["type"] == "decision"]}
    return Response(json.dumps(case, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="roko-case-{call_id}.json"'})


@app.get("/api/calls/{call_id}/replay")
async def call_replay(call_id: str, request: Request) -> dict:
    access.require_staff_or_token(request, "call", call_id)
    if call_id in S.SESSIONS:
        return S.SESSIONS[call_id].replay()
    path = settings.data_dir / "calls" / call_id / "replay.json"
    if not path.exists():
        raise HTTPException(404, "no replay")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/calls/{call_id}/clips/{name}")
async def call_clip(call_id: str, name: str, request: Request) -> FileResponse:
    access.require_staff_or_token(request, "call", call_id)
    if not re.fullmatch(r"[a-z0-9\-]+", call_id) or not re.fullmatch(r"\d{3}-(roko|caller)\.(mp3|wav|webm)", name):
        raise HTTPException(400, "bad name")
    path = settings.data_dir / "calls" / call_id / name
    if not path.exists():
        raise HTTPException(404, "no clip")
    return FileResponse(path)


@app.post("/api/calls/{call_id}/takeover")
async def takeover(call_id: str, request: Request) -> dict:
    access.require_staff(request)
    sess = S.SESSIONS.get(call_id)
    if not sess or sess.flow.ended:
        raise HTTPException(404, "no live call")
    async with sess.lock:
        await sess.flow.handoff("officer_takeover")
    return {"ok": True}


# ---------- v2: Roko calls the office for you ----------

@app.get("/api/directory")
async def get_directory() -> dict:
    d = directory.load()
    return {"checked_on": d["checked_on"], "about": d["about"], "entries": d["entries"]}


@app.get("/api/cases")
async def list_cases(request: Request) -> dict:
    access.require_staff(request)
    return {"cases": help_cases.recent()}


def _case_or_404(case_id: str, request: Request) -> help_cases.Case:
    access.require_staff_or_token(request, "case", case_id)
    c = help_cases.get(case_id)
    if not c:
        raise HTTPException(404, "case not found")
    return c


@app.get("/api/cases/{case_id}")
async def get_case(case_id: str, request: Request) -> dict:
    c = _case_or_404(case_id, request)
    demo = settings.outcall_mode != "live"
    live = [{**oc.public(), "join": f"/office?id={oc.id}&token={oc.token()}" if demo and oc.leg == "browser" else None}
            for oc in OFFICE_CALLS.values() if oc.case.id == case_id and not oc.ended]
    return {"case": c.public(), "live_calls": live}


@app.post("/api/cases/{case_id}/advance")
async def advance_case(case_id: str, request: Request, days: int = 0) -> dict:
    """Demo only: move this case's clock forward and run any follow-up that falls due."""
    if settings.outcall_mode == "live":
        raise HTTPException(400, "the demo clock is off in live mode")
    c = _case_or_404(case_id, request)
    return await followup.advance(c, days)


@app.get("/api/office/ringing")
async def office_ringing(request: Request) -> dict:
    access.require_staff(request)
    return {"calls": ringing()}


@app.websocket("/ws/office/{oc_id}")
async def office_ws(ws: WebSocket, oc_id: str) -> None:
    await legs.browser_leg(ws, oc_id)


@app.websocket("/twilio/office-stream")
async def twilio_office_stream(ws: WebSocket) -> None:
    await legs.phone_stream(ws)


@app.post("/twilio/office-status")
async def twilio_office_status(request: Request) -> Response:
    return await legs.status_webhook(request)


@app.post("/twilio/voice")
async def twilio_voice(request: Request) -> Response:
    return await twilio.voice_webhook(request, db)


@app.websocket("/twilio/stream")
async def twilio_stream(ws: WebSocket) -> None:
    await twilio.media_stream(ws)


@app.get("/")
async def root() -> dict[str, Any]:
    return {"service": "roko-api", "docs": "/docs", "health": "/api/health"}

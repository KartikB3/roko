"""Roko API: browser and phone channels, the officer console feed, call records and health."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import time
from contextlib import asynccontextmanager
from datetime import datetime
from collections import OrderedDict
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel

from . import access, budget, directory, phonebudget, stats, verify
from . import session as S
from . import twilio
from .help import cases as help_cases
from .help import followup
from .help.lines import LANGS
from .outcall import legs
from .outcall.office import OFFICE_CALLS, ringing
from .bus import bus
from .config import settings
from .db import DB
from .govclient import GovClient
from .guard import Guard
from .http import close as close_http
from .models import mask_msisdn
from .speech import tts

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("roko")


class _MaskPasscode(logging.Filter):
    """The console's WebSocket and export link still carry ?code=: keep it out of the access log."""
    _re = re.compile(r"([?&]code=)[^&\s\"]*")

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(self._re.sub(r"\1***", a) if isinstance(a, str) else a for a in record.args)
        return True


logging.getLogger("uvicorn.access").addFilter(_MaskPasscode())
# httpx logs every request URL at INFO; some providers' URLs carry ids we don't want in logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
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
    phonebudget.init(db)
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
            "stt": {"live": settings.has_stt, "chain": [
                n for p in settings.stt_order.split(",") for n in (
                    (["wispr"] if settings.wispr_api_key else []) if p.strip() == "wispr" else
                    (["google-cloud-speech"] if settings.google_tts_api_key else []) if p.strip() == "cloud" else
                    ([settings.stt_model, settings.stt_fallback_model] if settings.gemini_api_key else []) if p.strip() == "gemini" else [])
            ] if settings.has_stt else ["browser (Web Speech API)"]},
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
        "call_me": settings.has_twilio and settings.has_tts,
        "phone_budget": phonebudget.today() if settings.has_twilio else None,
        "bank_ledger": os.environ.get("BANK_LEDGER", "open"),
    }


class StartCall(BaseModel):
    visitor_id: Optional[str] = None
    name: str = ""                  # Shield: how Roko names the person when it joins
    mode: str = "voice"             # voice | text
    language: str = "hi"
    code: Optional[str] = None      # judge code: lifts the per-visitor limit
    flow: str = "report"            # report (the 1930-style complaint) | help (Roko calls the office for you)
    scripted: bool = False          # the /help scripted demo: its calls always ring the office page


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
                         "language": body.language if body.language in LANGS else "hi",
                         "flow": body.flow if body.flow in ("help", "shield") else "report", "name": body.name[:30],
                         "judge": judge, "scripted": body.scripted}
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
                         flow_kind=opts.get("flow", "report"), shield_name=opts.get("name", ""))
    if sess.case:
        # Live calls only for the judge code; a plain browser visitor's calls ring the office page.
        if opts.get("judge"):
            sess.case.details["live"] = "all"
        if opts.get("scripted"):
            sess.case.details["scripted"] = True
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
    return {"checked_on": d["checked_on"], "about": d["about"], "entries": d["entries"],
            "wanted_count": help_cases.wanted_count()}


@app.get("/api/directory/wanted")
async def directory_wanted(request: Request) -> dict:
    """Organisations people asked about that the list doesn't have yet: the next ones to check.
    Staff only: the names come from what callers said."""
    access.require_staff(request)
    return {"wanted": help_cases.wanted()}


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
    demo = not help_cases.calls_live(c)
    live = [{**oc.public(), "join": f"/office?id={oc.id}&token={oc.token()}" if demo and oc.leg == "browser" else None}
            for oc in OFFICE_CALLS.values() if oc.case.id == case_id and not oc.ended]
    return {"case": c.public(), "live_calls": live}


@app.post("/api/cases/{case_id}/advance")
async def advance_case(case_id: str, request: Request, days: int = 0) -> dict:
    """Demo only: move this case's clock forward and run any follow-up that falls due."""
    c = _case_or_404(case_id, request)
    if help_cases.calls_live(c):
        raise HTTPException(400, "the demo clock is off for live calls")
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


@app.post("/twilio/office-amd")
async def twilio_office_amd(request: Request) -> Response:
    return await legs.amd_webhook(request)


@app.post("/twilio/office-status")
async def twilio_office_status(request: Request) -> Response:
    return await legs.status_webhook(request)


# ---------- "Call me": Roko rings your phone ----------

class CallMe(BaseModel):
    phone: str
    office_phone: Optional[str] = None   # demo: a second phone that plays the office (judges only)
    office_browser: bool = False         # demo: the office is answered on the /office page; nothing real is dialled
    language: str = "hi"
    code: Optional[str] = None           # the judge code
    otp: Optional[str] = None            # everyone else: the one-time code sent to that phone
    visitor_id: Optional[str] = None
    shield: bool = False                 # Shield: Roko rings you to be merged into a suspicious call and listen
    name: str = ""                       # how Roko names the person when it joins a call ("Kamala asked me to join")


class SendCode(BaseModel):
    phone: str
    channel: str = "call"
    visitor_id: Optional[str] = None


@app.post("/api/callme/code")
async def call_me_code(body: SendCode, request: Request) -> JSONResponse:
    """Send a one-time code, so Roko only rings a phone whose owner asked for the call."""
    if not verify.ready():
        return JSONResponse({"error": "no_phone_line", "message": "The phone line isn't set up on this server yet."}, 400)
    phone = _indian_mobile(body.phone)
    if not phone:
        return JSONResponse({"error": "bad_number", "message": "Enter a 10-digit Indian mobile number."}, 400)
    day = time.strftime("%Y-%m-%d")
    ip = client_ip(request)
    if help_cases.count_outcall("otp:" + phone, day) >= 3 or help_cases.count_outcall("otp-ip:" + ip, day) >= 6:
        return JSONResponse({"error": "code_limit", "message": "Too many codes today. Try again tomorrow."}, 429)
    if db.spend_today() >= settings.daily_spend_cap_usd:
        return JSONResponse({"error": "spend_cap", "message": "Today's call budget is used up."}, 429)
    try:
        channel = await verify.send(phone, body.channel)
    except phonebudget.OverBudget as e:
        return JSONResponse({"error": e.reason, "message": e.message}, 429)
    except Exception as e:
        log.warning("verify send failed: %r", e)
        return JSONResponse({"error": "send_failed", "message": "Couldn't send the code. Try the other way (call or SMS)."}, 502)
    help_cases.add_outcall("otp:" + phone, day)
    help_cases.add_outcall("otp-ip:" + ip, day)
    return JSONResponse({"sent": True, "channel": channel})


def _indian_mobile(raw: Optional[str]) -> Optional[str]:
    d = "".join(ch for ch in (raw or "") if ch.isdigit())
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return "+91" + d if len(d) == 10 and d[0] in "6789" else None


@app.post("/api/callme")
async def call_me(body: CallMe, request: Request) -> JSONResponse:
    if not (settings.has_twilio and settings.has_tts):
        return JSONResponse({"error": "no_phone_line", "message": "The phone line isn't set up on this server yet."}, 400)
    judge = access.is_judge_code(body.code)
    phone = _indian_mobile(body.phone)
    if not phone:
        return JSONResponse({"error": "bad_number", "message": "Enter a 10-digit Indian mobile number."}, 400)
    if body.code and not judge:
        return JSONResponse({"error": "code_wrong", "message": "That judge code isn't right."}, 401)
    if not judge:
        # Everyone without the judge code proves the phone is theirs first, and gets no second phone.
        if body.office_phone:
            return JSONResponse({"error": "judges_only", "message": "The second phone is for the judges' demo."}, 400)
        if not body.otp:
            return JSONResponse({"error": "otp_needed", "message": "Get a code on that phone first."}, 401)
        try:
            ok = await verify.check(phone, body.otp)
        except Exception as e:
            log.warning("verify check failed: %r", e)
            ok = False
        if not ok:
            return JSONResponse({"error": "otp_wrong", "message": "That code isn't right, or it has expired."}, 401)
    office = _indian_mobile(body.office_phone) if body.office_phone else None
    if body.office_phone and not office:
        return JSONResponse({"error": "bad_office_number", "message": "The office phone must be a 10-digit Indian mobile."}, 400)
    if office == phone and not judge:      # judges may play the office on their own phone (call waiting)
        return JSONResponse({"error": "same_number", "message": "Use a different phone for the office."}, 400)
    ok, reason = guard.check(client_ip(request), body.visitor_id, paid=True, judge=judge)
    if not ok:
        return JSONResponse({"error": reason, "message": "Today's call limit is reached."}, 429)
    day = time.strftime("%Y-%m-%d")
    limit = settings.calls_per_number_per_day * (3 if judge else 1)
    if help_cases.count_outcall("callme:" + phone, day) >= limit:
        return JSONResponse({"error": "number_limit", "message": "This number has had enough calls today."}, 429)
    try:
        ref = await twilio.call_me(phone, language=body.language if body.language in LANGS else "hi",
                                   office_phone=office, office_browser=body.office_browser and not office,
                                   shield=body.shield, name=body.name[:30],
                                   visitor=body.visitor_id)
    except phonebudget.OverBudget as e:
        return JSONResponse({"error": e.reason, "message": e.message}, 429)
    except Exception as e:
        log.warning("call me failed: %r", e)
        return JSONResponse({"error": "dial_failed", "message": "Couldn't place the call. Check the Twilio setup."}, 502)
    help_cases.add_outcall("callme:" + phone, day)
    if not judge:
        guard.record(client_ip(request), body.visitor_id)
    if body.visitor_id:
        from .check import family
        family.link_phone(phone, body.visitor_id)
    return JSONResponse({"ref": ref, "token": access.token("callme", ref)})


@app.get("/api/callme/{ref}")
async def call_me_status(ref: str, request: Request) -> dict:
    access.require_staff_or_token(request, "callme", ref)
    info = twilio.CALLME.get(ref)
    if not info:
        raise HTTPException(404, "unknown call")
    out = {"status": info.get("status"), "call_id": info.get("call_id"), "case_id": info.get("case_id")}
    if info.get("call_id"):
        out["call_token"] = access.token("call", info["call_id"])
    if info.get("case_id"):
        out["case_token"] = access.token("case", info["case_id"])
    return out


# ---------- Demo Pay: put a simulated payment in the simulated bank ----------

DEMO_MSISDN = "+919812345678"      # the number browser calls use
_pays: dict[str, int] = {}


class DemoPay(BaseModel):
    phone: Optional[str] = None
    bank: str = "SBI"
    amount_inr: int
    to: str = "refund.help@ybl"


# ---------- Is this real? ----------

class CheckIn(BaseModel):
    text: str = ""          # the message as pasted or spoken (spoken "dot" / "slash" are understood)
    sender: str = ""        # what the SMS showed as sender: AX-SBIBNK-S, or a phone number
    caller: str = ""        # the number that called, for a phone call
    lang: str = "en"        # language of the spoken summary
    image: str = ""         # a screenshot instead of (or as well as) text: base64 or a data: URL, up to 4 MB
    mime: str = ""          # image/png, image/jpeg or image/webp when image isn't a data: URL
    visitor_id: str = ""    # the browser's visitor id, so the shared memory counts people, not clicks
    alert_family: bool = True   # ring the saved family member if this is a scam


_check_hits: dict[str, tuple[str, int]] = {}


@app.post("/api/check")
async def check_message(body: CheckIn, request: Request) -> JSONResponse:
    """Runs a message through India's rules and live lookups; free, no phone call, no keys needed."""
    from .check import check as run_check
    from .help import lines as HL
    ip = client_ip(request) or "?"
    hour = datetime.now().strftime("%Y%m%d%H")
    h, n = _check_hits.get(ip, (hour, 0))
    n = n + 1 if h == hour else 1
    _check_hits[ip] = (hour, n)
    if n > settings.checks_per_hour:
        return JSONResponse({"error": "limit", "message": "That's a lot of checks this hour. Try again in a bit."}, 429)
    if not (body.text.strip() or body.sender.strip() or body.caller.strip() or body.image):
        return JSONResponse({"error": "empty", "message": "Paste the message, or the number that called."}, 400)
    lang = body.lang if body.lang in HL.LANGS else "en"
    text, sender, seen = body.text[:3000], body.sender[:40], None
    if body.image:
        from .check import screenshot as SS
        try:
            raw, mime = SS.decode(body.image, body.mime)
            seen = await SS.read(raw, mime)
        except SS.CantRead as e:
            status = 400 if e.code in ("bad_image", "too_big", "not_a_message") else 503
            return JSONResponse({"error": e.code, "message": e.reason}, status)
        t2, s2 = SS.as_check_input(seen)
        text = (text + "\n" + t2).strip() if text else t2
        sender = sender or s2
    who = "v:" + body.visitor_id[:64] if body.visitor_id else "ip:" + ip
    r = await run_check(text, sender, body.caller[:20], visitor=who, source="screenshot" if seen is not None else "web")
    out = r.public()
    if seen is not None:
        out["read_from_image"] = seen    # shown so the person can see what Roko read
    reds = [c for c in r.checks if c.status == "fail" and f"C_{c.id}" in HL.LINES][:2]
    if r.verdict == "scam":
        reasons = " ".join(HL.line(f"C_{c.id}", lang, **{k: str(v) for k, v in c.data.items()}) for c in reds)
        say = [HL.line("P_CHECK_SCAM", lang, reasons=reasons), HL.line("P_SCAM_NEXT", lang)]
    elif r.verdict == "suspicious":
        say = [HL.line("P_CHECK_SUSPICIOUS", lang)]
    elif r.verdict == "no_red_flags":
        say = [HL.line("P_CHECK_CLEAN", lang), HL.line("P_CHECK_SAFE_HABITS", lang)]
    else:
        say = [HL.line("P_CHECK_NEED_MORE", lang)]
    if r.call:
        say.append(HL.line("P_CHECK_CONFIRM", lang, office=r.call["name"]))
    fam = None
    if r.verdict == "scam" and body.visitor_id and body.alert_family:
        from .check import family
        fam = await family.maybe_alert("v:" + body.visitor_id[:64], r, " ".join(
            HL.line(f"C_{c.id}", lang, **{k: str(v) for k, v in c.data.items()}) for c in reds[:1]))
        if fam and fam["status"] == "calling":
            say.append(HL.line("P_FAMILY_TOLD", lang, relation=_relation_word(fam["relation"], lang)))
    out["family_alert"] = fam
    out["say"] = " ".join(say)
    out["lang"] = lang
    _remember_say(out["say"], lang)
    return JSONResponse(out)


# Only summaries the checker itself just wrote can be spoken, so this can't be used to make
# Roko's voice say anything else on our key.
_recent_says: "OrderedDict[str, None]" = OrderedDict()


def _say_key(text: str, lang: str) -> str:
    return hashlib.sha256(f"{lang}|{text}".encode()).hexdigest()


def _remember_say(text: str, lang: str) -> None:
    _recent_says[_say_key(text, lang)] = None
    while len(_recent_says) > 500:
        _recent_says.popitem(last=False)


class SayIn(BaseModel):
    text: str
    lang: str = "en"


@app.post("/api/check/say")
async def check_say(body: SayIn) -> Response:
    """Roko's voice reading a verdict the checker produced (mp3)."""
    if _say_key(body.text, body.lang) not in _recent_says:
        return JSONResponse({"error": "unknown", "message": "Only a fresh check's summary can be spoken."}, 403)
    audio, _cost, _voice = await tts.synthesize(body.text, body.lang, "mp3")
    if not audio:
        return JSONResponse({"error": "no_voice", "message": "The voice isn't available right now."}, 503)
    return Response(content=audio, media_type="audio/mpeg")


def _relation_word(rel: str, lang: str) -> str:
    from .help import lines as HL
    return HL.relation_word(rel, lang) if rel in HL.RELATIONS else HL.word("family_member", lang) if lang in HL.SOUTH_LANGS \
        else {"hi": "परिवार", "mr": "कुटुंब"}.get(lang, "family")


class FamilyIn(BaseModel):
    visitor_id: str
    phone: str = ""
    relation: str = "family"
    owner_name: str = ""
    lang: str = "en"
    code: str = ""          # the one-time code the family member got, or the judge code


@app.post("/api/family/code")
async def family_code(body: FamilyIn, request: Request) -> JSONResponse:
    """Step 1: send the family member a one-time code, so only a phone whose owner agrees gets alerts."""
    if access.is_judge_code(body.code):
        return JSONResponse({"sent": False, "judge": True})
    return await call_me_code(SendCode(phone=body.phone, channel="sms"), request)


@app.post("/api/family")
async def family_save(body: FamilyIn) -> JSONResponse:
    """Step 2: save the family member once their code (or the judge code) checks out."""
    from .check import family
    phone = _indian_mobile(body.phone)
    if not phone or not body.visitor_id:
        return JSONResponse({"error": "bad_number", "message": "Enter a 10-digit Indian mobile number."}, 400)
    if not access.is_judge_code(body.code):
        try:
            ok = await verify.check(phone, body.code)
        except Exception:
            ok = False
        if not ok:
            return JSONResponse({"error": "code_wrong", "message": "That code isn't right, or it expired."}, 401)
    from .help.lines import LANGS as _L
    family.save("v:" + body.visitor_id[:64], phone, body.relation, body.owner_name, body.lang if body.lang in _L else "en")
    return JSONResponse({"saved": True, "family": family.public(family.get("v:" + body.visitor_id[:64]))})


@app.get("/api/family")
async def family_get(visitor_id: str) -> dict:
    from .check import family
    return {"family": family.public(family.get("v:" + visitor_id[:64]))}


@app.delete("/api/family")
async def family_remove(visitor_id: str) -> dict:
    from .check import family
    family.remove("v:" + visitor_id[:64])
    return {"removed": True}


@app.post("/api/demo-pay")
async def demo_pay(body: DemoPay, request: Request) -> JSONResponse:
    """Simulated. Lets a judge make a 'payment' that the simulated bank will then find, so
    they can try to lie to Roko about it. No real money, bank or app is involved."""
    from .banks import BANKS
    key = f"{time.strftime('%Y-%m-%d')}|{client_ip(request)}"
    if _pays.get(key, 0) >= 30:
        return JSONResponse({"error": "limit", "message": "That's enough demo payments for today."}, 429)
    if body.bank not in BANKS or not (1 <= body.amount_inr <= 10_000_000):
        return JSONResponse({"error": "bad_request", "message": "Pick a bank and an amount up to ₹1 crore."}, 400)
    to = body.to.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{2,40}@[a-z]{2,20}", to):
        return JSONResponse({"error": "bad_upi", "message": "Use a UPI ID like refund.help@ybl."}, 400)
    phone = _indian_mobile(body.phone) if body.phone else DEMO_MSISDN
    if not phone:
        return JSONResponse({"error": "bad_number", "message": "Enter a 10-digit Indian mobile, or leave it empty."}, 400)
    _pays[key] = _pays.get(key, 0) + 1
    res = await gov.demo_pay(phone, body.bank, body.amount_inr, to)
    d = res["debit"]
    return JSONResponse({"simulated": True, "from": mask_msisdn(phone),
                         "debit": {k: d[k] for k in ("ref", "amount_inr", "at", "beneficiary", "bank")},
                         "ledger": os.environ.get("BANK_LEDGER", "open")})


@app.get("/api/check/stats")
async def check_stats() -> dict:
    """Checks run and scams caught this week, and the scam links most often seen. No personal data."""
    from .check import memory
    return memory.stats()


@app.get("/api/stats")
async def proof_stats(since: Optional[str] = None) -> dict:
    """Totals and failure reasons from real use, for /proof. No personal data."""
    if since and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", since):
        raise HTTPException(400, "since must be YYYY-MM-DD")
    return stats.compute(db, since)


@app.post("/twilio/whisper")
async def twilio_whisper(request: Request) -> Response:
    return await twilio.whisper(request)


@app.post("/twilio/callme-status")
async def twilio_callme_status(request: Request) -> Response:
    return await twilio.callme_status(request)


@app.websocket("/ws/watch/{call_id}")
async def watch_ws(ws: WebSocket, call_id: str) -> None:
    """One call's events, live: the big screen during a phone demo. Needs that call's token."""
    await ws.accept()
    if not (access.has_token(ws, "call", call_id) or (access.locked() and access.is_staff(ws))):
        await ws.send_json({"type": "error", "message": "not allowed"})
        await ws.close(code=4401)
        return
    q = bus.subscribe()
    try:
        sess = S.SESSIONS.get(call_id)
        for e in (sess.events if sess else []):
            await ws.send_json(e)
        while True:
            e = await q.get()
            if e.get("call_id") == call_id and not str(e.get("type", "")).startswith("office_"):
                await ws.send_json(e)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        bus.unsubscribe(q)


@app.post("/twilio/whatsapp")
async def twilio_whatsapp(request: Request) -> Response:
    """Twilio's WhatsApp sandbox: a forwarded message, screenshot or voice note to check."""
    from . import whatsapp
    return await whatsapp.webhook(request)


@app.get("/media/{token}")
async def media_file(token: str) -> Response:
    """Roko's voice-note replies, for Twilio to fetch (an hour each, unguessable names)."""
    from . import whatsapp
    return whatsapp.media(token)


@app.post("/twilio/voice")
async def twilio_voice(request: Request) -> Response:
    return await twilio.voice_webhook(request, db)


@app.post("/twilio/missed")
async def twilio_missed(request: Request) -> Response:
    return await twilio.missed_webhook(request)


@app.websocket("/twilio/stream")
async def twilio_stream(ws: WebSocket) -> None:
    await twilio.media_stream(ws)


@app.get("/")
async def root() -> dict[str, Any]:
    return {"service": "roko-api", "docs": "/docs", "health": "/api/health"}

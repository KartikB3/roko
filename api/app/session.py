"""One live call: ties a channel (browser or phone) to speech, understanding, the call flow,
the recorder and the officer console. Every turn runs the same steps:

  audio → speech-to-text → OTP check → understanding (validated) → call flow → voice → channel
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Optional

from . import templates as T
from . import access, bridge
from .bus import bus
from .config import settings
from .db import DB
from .flow import IST, CallFlow
from .govclient import GovClient
from .help import cases as help_cases
from .help.flow import HelpFlow
from .help.understand import Said
from .help.understand import understand as help_understand
from .models import Complaint, NLUResult, mask_msisdn
from .nlu import rules, understand
from .speech import stt, tts
from .speech.audio import ulaw_to_pcm16, wav_bytes

log = logging.getLogger("roko.session")

SESSIONS: dict[str, "CallSession"] = {}
_gov: Optional[GovClient] = None
_db: Optional[DB] = None


def init(db: DB, gov: GovClient) -> None:
    global _db, _gov
    _db, _gov = db, gov
    help_cases.init(db)


def now_ist() -> datetime:
    return datetime.now(IST)


def retime(events: list[dict]) -> list[dict]:
    """Event times as the caller heard them. Lines are emitted back to back but play one
    after another, so each line starts when the previous one ends, and nothing that came
    after a line is shown before that line starts."""
    head = 0.0      # when the audio queued so far finishes
    floor = 0.0     # no event may move before this
    out = []
    for e in events:
        e = dict(e)
        t = max(e["t"], floor)
        if e["type"] == "say":
            t = max(t, head)
            head = t + float(e.get("dur") or 0)
        elif e["type"] in ("caption", "barge_in"):
            head = min(head, t) if e["type"] == "barge_in" else head
        e["t"] = round(t, 2)
        floor = t
        out.append(e)
    return out


class CallSession:
    def __init__(self, *, call_id: str, channel: str, language: str = "hi", msisdn: Optional[str] = None,
                 visitor: Optional[str] = None, stt_mode: str = "server", tts_mode: str = "server",
                 audio_format: str = "mp3", silence: bool = True,
                 send: Optional[Callable[[dict], Awaitable[None]]] = None,
                 play: Optional[Callable[[bytes, str], Awaitable[None]]] = None,
                 flow_kind: str = "report", shield_name: str = ""):
        assert _db is not None and _gov is not None, "session.init() first"
        self.call_id = call_id
        self.channel = channel
        self.visitor = visitor
        self.stt_mode = stt_mode
        self.tts_mode = tts_mode if settings.has_tts else "browser"
        self.audio_format = audio_format
        self.silence_enabled = silence
        self.send = send
        self.play = play
        self.started = time.monotonic()
        self.started_at = now_ist()
        self.seq = 0
        self.cost = 0.0
        self.speaking = False
        self.busy = False
        self.last_activity = time.monotonic()
        self.fired: set[int] = set()
        self.lock = asyncio.Lock()
        self.closed = False
        self.answered = False
        self.dir = settings.data_dir / "calls" / call_id
        self.events: list[dict] = []
        self.complaint = Complaint(call_id=call_id, channel=channel, language=language, caller_msisdn=msisdn)
        if msisdn:
            self.complaint.callback_number.value = msisdn
            self.complaint.callback_number.status = "confirmed"
        self.case: Optional[help_cases.Case] = None
        if flow_kind == "shield":
            from .shield import ShieldFlow
            who = ("v:" + visitor[:64]) if visitor else ("p:" + msisdn if msisdn and channel == "phone" else "")
            self.flow = ShieldFlow(self._on_flow_event, language, name=shield_name, who=who, now=now_ist)
        elif flow_kind == "help":
            from .outcall import dialer
            self.case = help_cases.new_case(call_id, language, msisdn)
            self.flow = HelpFlow(self.case, self._on_flow_event, lock=self.lock, dial=dialer.place,
                                 on_switch=self.switch_to_report, sms=self._sms, call_back=self._call_back)
            self.flow.visitor = visitor
        else:
            self.flow = CallFlow(self.complaint, _gov, self._on_flow_event, now=now_ist)
        self._ticker_task: Optional[asyncio.Task] = None
        self.on_end: Optional[Callable[[], Awaitable[None]]] = None
        self.call_sid: Optional[str] = None      # Twilio's id for this call, on the phone channel
        self._wire(self.flow)

    # ---------- joining calls (phone channel only) ----------

    def _wire(self, flow: Any) -> None:
        flow.can_transfer = self._can_transfer
        flow.transfer = self._transfer
        flow.can_join = self._can_join
        flow.join_office = self._join_office

    def _can_join(self) -> bool:
        return bool(self.channel == "phone" and self.call_sid and bridge.ready())

    def _can_transfer(self) -> bool:
        return self._can_join() and bool(settings.handoff_number)

    async def _quiet(self, *others: Any, limit: float = 20.0) -> None:
        """Wait until Roko has finished speaking on this call (and on the other calls)."""
        end = time.monotonic() + limit
        await asyncio.sleep(0.3)
        while time.monotonic() < end and (self.speaking or any(getattr(o, "speaking", False) for o in others)):
            await asyncio.sleep(0.2)
        await asyncio.sleep(0.4)

    async def _transfer(self, summary: str) -> bool:
        if not self._can_transfer():
            return False
        await self._quiet()
        return await bridge.transfer(self.call_sid or "", summary, self.complaint.language)

    async def _join_office(self, oc: Any) -> bool:
        if not (self._can_join() and getattr(oc, "leg", "") == "phone" and getattr(oc, "twilio_sid", None)):
            return False
        await self._quiet(oc)
        return await bridge.join(f"roko-{oc.id}", [self.call_sid or "", oc.twilio_sid])

    # ---------- lifecycle ----------

    async def start(self) -> None:
        SESSIONS[self.call_id] = self
        _db.call_started(self.call_id, self.channel, self.complaint.language, self.visitor)
        await self.emit("call_started", {"channel": self.channel, "language": self.complaint.language,
                                         "started_at": self.started_at.isoformat(timespec="seconds"),
                                         "stt": self.stt_mode if settings.has_stt or self.stt_mode == "browser" else "browser",
                                         "tts": self.tts_mode, "nlu": self.nlu_name(),
                                         "msisdn": self.mask(self.complaint.caller_msisdn)})
        async with self.lock:
            await self.flow.start()
        self._ticker_task = asyncio.create_task(self._ticker())

    @staticmethod
    def mask(msisdn: Optional[str]) -> Optional[str]:
        return mask_msisdn(msisdn)

    @staticmethod
    def nlu_name() -> str:
        if settings.anthropic_api_key:
            return "haiku"
        if settings.gemini_api_key:
            return "gemini"
        return "rules"

    @property
    def kind(self) -> str:
        return getattr(self.flow, "kind", "report")

    async def _sms(self, msisdn: str, body: str) -> None:
        try:
            await _gov.send_sms(msisdn, body)
            await self.emit("sms", {"to": self.mask(msisdn), "body": body})
        except Exception as e:
            log.warning("sms failed: %s", e)

    async def _call_back(self, msisdn: str, text: str) -> None:
        """Ring the person back with the answer (phone callers only; the page shows it for web)."""
        if self.channel == "phone" and settings.has_twilio:
            from .outcall import dialer
            await dialer.twilio_say_call(msisdn, text, self.complaint.language)

    async def switch_to_report(self, text: str) -> None:
        """Money already left the account: the report flow takes this call from here."""
        if self.case:
            self.case.status = "closed"
            self.case.log("Handed to the report flow (money already gone)")
            help_cases.save(self.case)
        self.complaint.language = self.case.language if self.case else self.complaint.language
        cf = CallFlow(self.complaint, _gov, self._on_flow_event, now=now_ist)
        cf.state = "STORY"
        cf.answered_at = cf.now()
        self._wire(cf)
        self.flow = cf
        await self.emit("flow", {"flow": "report"})
        nlu = await understand(text, expecting=None, now=now_ist(), context={}, on_cost=self.add_cost)
        await cf.on_utterance(text, nlu)

    async def hangup(self, reason: str = "caller_hung_up") -> None:
        """The caller left. Keep what was said, for an officer."""
        if self.flow.ended:
            return
        async with self.lock:
            if self.flow.ended:
                return
            if self.kind == "help":
                await self.flow.person_left()
                await self.flow.end(reason)
                return
            if any(self.complaint.slot(f).status != "missing" for f in ("amount_inr", "bank", "fraud_time")):
                self.complaint.summary_en = self.flow.summary()
            await self.flow.end(reason)

    async def _ticker(self) -> None:
        try:
            while not self.flow.ended:
                await asyncio.sleep(1)
                if time.monotonic() - self.started > getattr(self.flow, "max_seconds", settings.max_call_seconds):
                    async with self.lock:
                        await self.flow.time_up()
                    break
                if not self.silence_enabled or self.speaking or self.busy:
                    continue
                quiet = time.monotonic() - self.last_activity
                for level in (5, 15, 30):
                    if quiet >= level and level not in self.fired:
                        self.fired.add(level)
                        async with self.lock:
                            await self.flow.on_silence(level)
        except asyncio.CancelledError:
            pass

    def activity(self) -> None:
        self.last_activity = time.monotonic()
        self.fired.clear()

    def playback_done(self) -> None:
        self.speaking = False
        self.activity()

    # ---------- events ----------

    async def emit(self, kind: str, payload: dict, audio: Optional[bytes] = None, audio_mime: str = "audio/mpeg") -> dict:
        evt: dict[str, Any] = {"type": kind, "t": round(time.monotonic() - self.started, 2), "seq": self.seq,
                               "call_id": self.call_id, **payload}
        self.seq += 1
        if kind == "call_ended":
            evt["cost_usd"] = round(self.cost, 4)
        self.events.append(evt)
        try:
            _db.add_event(self.call_id, evt)
        except Exception as e:  # storage problems never break a call
            log.warning("db event failed: %s", e)
        bus.publish(evt)
        if self.send:
            out = dict(evt)
            if audio is not None:
                out["audio"] = base64.b64encode(audio).decode()
                out["audio_mime"] = audio_mime
            try:
                await self.send(out)
            except Exception:
                pass
        if kind == "call_ended":
            await self._finish(evt)
        return evt

    def save_clip(self, name: str, data: bytes) -> Optional[str]:
        if not settings.record_audio:
            return None
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / name).write_bytes(data)
            return name
        except OSError:
            return None

    async def add_cost(self, what: str, usd: float) -> None:
        if usd <= 0:
            return
        self.cost += usd
        try:
            _db.add_spend(usd)
        except Exception:
            pass

    async def _on_flow_event(self, kind: str, payload: dict) -> None:
        if kind == "metric" and "time_to_answer" in payload:
            return   # measured below, once the first line's audio is actually ready
        if kind != "say":
            await self.emit(kind, payload)
            return
        speech = payload.pop("speech", payload["text"])
        audio, clip = None, None
        fmt = "ulaw8k" if self.audio_format == "ulaw8k" else "mp3"
        if self.tts_mode == "server":
            audio, cost, voice = await tts.synthesize(speech, payload["lang"], fmt, slow=payload.get("slow", False))
            await self.add_cost("tts", cost)
            if audio:
                payload["voice"] = voice
                if fmt == "mp3":
                    clip = self.save_clip(f"{self.seq:03d}-roko.mp3", audio)
                else:
                    clip = self.save_clip(f"{self.seq:03d}-roko.wav", wav_bytes(ulaw_to_pcm16(audio), 8000))
        if clip:
            payload["clip"] = clip
        if audio:
            # MP3 from Google TTS is 32 kbps; phone audio is 8,000 mu-law bytes a second
            payload["dur"] = round(len(audio) * 8 / 32000 if fmt == "mp3" else len(audio) / 8000, 2)
        payload["speech"] = speech
        if audio is None:
            payload["browser_voice"] = True
        self.speaking = True
        if not self.answered:
            self.answered = True
            await self.emit("metric", {"time_to_answer": round(time.monotonic() - self.started, 1)})
        if self.play and audio and fmt == "ulaw8k":
            await self.emit(kind, payload)
            await self.play(audio, f"say-{self.seq - 1}")
        else:
            await self.emit(kind, payload, audio=audio if self.channel == "web" else None)

    # ---------- turns ----------

    def nlu_context(self) -> dict:
        known = {f: self.complaint.slot(f).value for f in ("amount_inr", "fraud_time", "bank", "transaction_ids",
                                                           "scammer_upi_id", "scammer_phone")
                 if self.complaint.slot(f).status != "missing"}
        last_q = self.flow.last_question
        return {"known": known, "last_question_en": T.gloss(last_q[0], **{k: (v.pick("en", False) if hasattr(v, "pick") else v)
                                                                             for k, v in last_q[1].items()}) if last_q else None}

    async def on_text(self, text: str, *, source: str = "typed", language: Optional[str] = None,
                      confidence: Optional[float] = None, stt_provider: Optional[str] = None,
                      stt_ms: Optional[int] = None, clip: Optional[bytes] = None, clip_ext: str = "wav") -> None:
        self.activity()
        async with self.lock:
            if self.flow.ended:
                return
            self.busy = True
            try:
                await self._turn(text, source, language, confidence, stt_provider, stt_ms, clip, clip_ext)
            except Exception as e:   # a bug must never leave the caller in silence
                log.exception("turn failed on %s: %s", self.call_id, e)
                try:
                    if self.kind == "help":
                        await self.flow.say("P_UNCLEAR", ask=True)
                    else:
                        await self.flow.say("UNCLEAR")
                except Exception:
                    pass
            finally:
                self.busy = False
                self.activity()

    async def _turn(self, text, source, language, confidence, stt_provider, stt_ms, clip, clip_ext) -> None:
        raw = (text or "").strip()
        kind = rules.sensitive(raw)
        shown = rules.redact(raw) if kind else raw
        cap: dict[str, Any] = {"who": "caller", "text": shown or "…", "source": source,
                               "language": language or rules.detect_language(shown), "redacted": bool(kind)}
        if confidence is not None:
            cap["confidence"] = round(confidence, 2)
        if stt_provider:
            cap["stt"] = stt_provider
        if clip and not kind:
            name = self.save_clip(f"{self.seq:03d}-caller.{clip_ext}", clip)
            if name:
                cap["clip"] = name
        if not raw:
            cap["unclear"] = True
        cap_evt = await self.emit("caption", cap)

        t0 = time.perf_counter()
        if self.kind == "shield":
            # Listening only: code reads every sentence; no language model, nothing to ask back.
            await self.flow.on_heard(shown if kind else raw, sensitive=kind)
            return
        if self.kind == "help":
            if kind:
                said = Said(sensitive=kind, language=cap["language"])
            elif not raw:
                said = Said(language=self.complaint.language)
            else:
                said = await help_understand(raw, expecting=self.flow.expecting_for_nlu())
            if said.gloss_en and cap["language"] != "en" and not kind:
                await self.emit("gloss", {"of": cap_evt["seq"], "text": said.gloss_en})
            await self.emit("latency", {"stt_ms": stt_ms, "nlu_ms": int((time.perf_counter() - t0) * 1000),
                                        "nlu": said.source, "stt": stt_provider})
            await self.flow.on_said(shown if kind else raw, said)
            return
        if kind:
            nlu = NLUResult(intent="answer", sensitive=kind, language=cap["language"], source="rules")
        elif not raw:
            nlu = NLUResult(intent="unclear", language=self.complaint.language, source="rules")
        else:
            nlu = await understand(raw, expecting=self.flow.expecting_for_nlu(), now=now_ist(),
                                   context=self.nlu_context(), on_cost=self.add_cost)
        if nlu.gloss_en and cap["language"] != "en" and not kind:
            await self.emit("gloss", {"of": cap_evt["seq"], "text": nlu.gloss_en})
        await self.emit("latency", {"stt_ms": stt_ms, "nlu_ms": int((time.perf_counter() - t0) * 1000),
                                    "nlu": nlu.source, "stt": stt_provider})
        await self.flow.on_utterance(shown if kind else raw, nlu)

    async def on_audio(self, audio: bytes, mime: str = "audio/wav", rate: int = 16000, clip_ext: str = "wav") -> None:
        """A finished caller turn as audio (browser WAV or phone audio converted to WAV)."""
        self.activity()
        if self.flow.ended:
            return
        self.busy = True
        try:
            # The help flow keeps the language on the case ("English mein baat karo" switches it there).
            hint = self.case.language if self.case and self.case.language else self.complaint.language
            tr = await stt.transcribe(audio, mime, rate, lang_hint=hint)
        finally:
            self.busy = False
        if tr:
            await self.add_cost("stt", tr.cost_usd)
        if not tr or not tr.text or tr.confidence < 0.3:
            await self.on_text("", source="stt", stt_provider=tr.provider if tr else "none",
                               confidence=tr.confidence if tr else 0.0, clip=audio, clip_ext=clip_ext)
            return
        await self.on_text(tr.text, source="stt", language=tr.language, confidence=tr.confidence,
                           stt_provider=tr.provider, stt_ms=tr.latency_ms, clip=audio, clip_ext=clip_ext)

    async def on_dtmf(self, digits: str) -> None:
        await self.on_text(digits, source="keypad")

    async def barge_in(self) -> None:
        self.speaking = False
        self.activity()
        await self.emit("barge_in", {})

    # ---------- the end ----------

    async def _finish(self, evt: dict) -> None:
        if self.closed:
            return
        self.closed = True
        if self._ticker_task and self._ticker_task is not asyncio.current_task():
            self._ticker_task.cancel()
        complaint = self.complaint.public()
        try:
            _db.call_ended(self.call_id, evt.get("reason", ""), complaint, self.cost)
        except Exception as e:
            log.warning("db end failed: %s", e)
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / "replay.json").write_text(json.dumps(self.replay(), ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
        asyncio.get_running_loop().call_later(900, lambda: SESSIONS.pop(self.call_id, None))
        if self.on_end:
            try:
                await self.on_end()
            except Exception:
                pass

    def replay(self) -> dict:
        when = self.started_at.strftime("%d %b %Y, %H:%M IST")
        events = retime([access.scrub({k: v for k, v in e.items() if k != "call_id"}) for e in self.events])
        return {
            "call_id": self.call_id,
            "kind": "recorded",
            "label": f"Replay of a real call, recorded {when}",
            "channel": self.channel,
            "language": T.LANG_BCP47.get(self.complaint.language, "hi-IN"),
            "duration": round(max((e["t"] + e.get("dur", 0) for e in events), default=0), 2),
            "events": events,
        }

    def snapshot(self) -> dict:
        return {"call_id": self.call_id, "channel": self.channel, "state": self.flow.state, "flow": self.kind,
                "started_at": self.started_at.isoformat(timespec="seconds"), "ended": self.flow.ended,
                "complaint": self.complaint.public(), "case": self.case.public() if self.case else None,
                "events": self.events[-300:]}

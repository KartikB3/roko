"""One call Roko places for a person: to an office, an employer or a family member.

The conversation is a small state machine, decided by code:

  RINGING → INTRO (says it is an AI, and for whom) → ASK (the approved question) → LISTEN
  LISTEN → CLARIFY (at most twice) | HOLD | REF (asks for a reference number) → BYE → ENDED

Every line passes the outgoing-line check before it is spoken (guard.py). Only the facts the
person approved are said. Roko never gives an OTP, PIN or ID number, never agrees to pay or
to anything else, and if the office will only talk to the account holder, it says the person
will call them and ends. The office's reply is read into one structured answer (hear.py);
the person is told what that answer means, never a model's words.

The same engine runs whether the other side is a phone (Twilio media stream) or the demo
office page in a browser: a leg only carries text and audio.
"""
from __future__ import annotations

import asyncio
import base64
import logging
import secrets
import time
from typing import Any, Awaitable, Callable, Optional

from .. import access
from ..bus import bus
from ..config import settings
from ..translit import to_latin
from ..validators import fmt_inr
from ..help import cases as C
from ..help import lines as L
from ..speech import stt, tts
from ..speech.audio import ulaw_to_pcm16, wav_bytes
from .guard import check_line
from .hear import Heard, hear, reference_in

log = logging.getLogger("roko.office")

OFFICE_CALLS: dict[str, "OfficeCall"] = {}
Emit = Callable[[str, dict], Awaitable[None]]

MAX_CLARIFY = 2
RING_TIMEOUT_S = 60


class OfficeCall:
    def __init__(self, case: C.Case, plan: C.Plan, *, on_event: Optional[Emit] = None,
                 on_done: Optional[Callable[["OfficeCall"], Awaitable[None]]] = None):
        self.id = "oc-" + secrets.token_hex(5)
        self.case = case
        self.plan = plan
        self.on_event = on_event
        self.on_done = on_done
        self.state = "RINGING"
        self.leg: str = "none"                 # browser | phone
        # Office lines exist in Hindi and English only: a Kannada or Telugu speaker's calls go out in English.
        self.lang = "en" if plan.person_lang in ("en", "kn", "te", "ta", "bn") else "hi"
        self.transcript: list[dict] = []
        self.heard: list[dict] = []
        self.clarify = 0
        self.asked_ref = False
        self.pending: Optional[Heard] = None
        self.verdict: Optional[dict] = None
        self.ended = False
        self.started = time.monotonic()
        self.answered_at: Optional[float] = None
        self.blocked = 0
        self.seq = 0
        self.lock = asyncio.Lock()
        # set by the leg
        self.send: Optional[Callable[[dict], Awaitable[None]]] = None
        self.play: Optional[Callable[[bytes, str], Awaitable[None]]] = None
        self.hangup_leg: Optional[Callable[[], Awaitable[None]]] = None
        self.audio_format = "mp3"
        self.twilio_sid: Optional[str] = None
        self.speaking = False
        self.last_heard = time.monotonic()
        self._ring_task: Optional[asyncio.Task] = None
        self._tick_task: Optional[asyncio.Task] = None
        # set by the help flow: true when both this call and the person's are real phone calls,
        # so a "yes, I'm coming" or "only the account holder" ends with the two joined
        self.can_join: Callable[[], bool] = lambda: False
        # phone menus (company lines): what Roko has pressed, and how it's getting on
        self.menu_done: set[str] = set()
        self.presses = 0
        self.menu_waits = 0
        self.menu_inputs = 0
        self.reconnecting = False              # true while Twilio swaps the stream to play key tones
        OFFICE_CALLS[self.id] = self

    # ---------- what pages see ----------

    def token(self) -> str:
        return access.token("office", self.id)

    def public(self) -> dict[str, Any]:
        return {"id": self.id, "case_id": self.case.id, "state": self.state, "leg": self.leg,
                "purpose": self.plan.purpose, "qkind": self.plan.qkind, "office": self.plan.office_name,
                "number": self.plan.number_display, "source": self.plan.source, "checked": self.plan.checked,
                "first_name": self.plan.first_name, "question_en": self.plan.question_en,
                "transcript": self.transcript, "verdict": self.verdict, "ended": self.ended, "blocked": self.blocked}

    async def emit(self, kind: str, payload: dict, audio: Optional[bytes] = None, mime: str = "audio/mpeg") -> None:
        evt = {"type": kind, "office_call_id": self.id, "case_id": self.case.id, "seq": self.seq,
               "t": round(time.monotonic() - self.started, 2), **payload}
        self.seq += 1
        bus.publish({**evt, "call_id": self.case.call_id or self.case.id})
        if self.on_event:
            try:
                await self.on_event(kind, dict(evt))
            except Exception as e:
                log.warning("office event relay failed: %s", e)
        if self.send:
            out = dict(evt)
            if audio is not None:
                out["audio"] = base64.b64encode(audio).decode()
                out["audio_mime"] = mime
            try:
                await self.send(out)
            except Exception:
                pass

    async def set_state(self, state: str) -> None:
        self.state = state
        await self.emit("office_state", {"state": state})

    # ---------- lines ----------

    def _q(self, lang: Optional[str] = None) -> str:
        lang = lang or self.lang
        q = to_latin(self.plan.question_en) if lang == "en" else self.plan.question_hi
        return q[:1].upper() + q[1:] if q else q

    async def say(self, key: str, **kw) -> None:
        kw.setdefault("name", self.plan.first_name or ("the caller" if self.lang == "en" else "कॉलर"))
        text = L.line(key, self.lang, **kw)
        if self.lang == "en":
            text = to_latin(text)    # a Kannada or Telugu name, said by an English voice
        gloss = L.line(key, "en", **{**kw, "question": self.plan.question_en}) if self.lang != "en" else None
        chk = check_line(text, self.plan.approved_digits())
        if not chk.ok:
            self.blocked += 1
            log.warning("blocked an outgoing line (%s) on %s", ",".join(chk.reasons), self.id)
            await self.emit("office_blocked", {"reasons": chk.reasons})
            text = L.line("O_SAFE", self.lang, question=self._q())
            if not check_line(text, self.plan.approved_digits()).ok:
                text = L.line("O_BYE", self.lang)
            gloss = None
        self.transcript.append({"who": "roko", "text": text, "gloss": gloss, "key": key})
        audio, mime = None, "audio/mpeg"
        if settings.has_tts:
            fmt = "ulaw8k" if self.audio_format == "ulaw8k" else "mp3"
            audio, _cost, _voice = await tts.synthesize(text, self.lang, fmt)
        self.speaking = True
        if self.play and audio and self.audio_format == "ulaw8k":
            await self.emit("office_say", {"who": "roko", "text": text, "gloss": gloss, "key": key, "lang": self.lang})
            await self.play(audio, f"oc-{self.seq}")
        else:
            await self.emit("office_say", {"who": "roko", "text": text, "gloss": gloss, "key": key, "lang": self.lang,
                                           "browser_voice": audio is None},
                            audio=audio if self.leg == "browser" else None)
        if self.leg != "phone":
            self.speaking = False

    # ---------- lifecycle ----------

    async def ring(self, leg: str) -> None:
        """The call is placed; it rings until a leg answers or the timeout passes."""
        self.leg = leg
        await self.emit("office_ring", {"call": self.public(), "join": f"/office?id={self.id}&token={self.token()}"})
        self._ring_task = asyncio.create_task(self._ring_timeout())

    async def _ring_timeout(self) -> None:
        try:
            await asyncio.sleep(RING_TIMEOUT_S)
            if self.state == "RINGING" and not self.ended:
                await self.finish(Heard(answer="no_answer"), reason="no_answer", say_bye=False)
        except asyncio.CancelledError:
            pass

    async def answer(self) -> None:
        """The other side picked up: introduce, ask, listen."""
        async with self.lock:
            if self.state != "RINGING" or self.ended:
                return
            if self._ring_task:
                self._ring_task.cancel()
            self.answered_at = time.monotonic()
            self.last_heard = time.monotonic()
            if self.plan.menu and self.leg == "phone":
                # A company line: listen first. A menu gets keys pressed; a person gets the introduction.
                await self.set_state("MENU")
                self._tick_task = asyncio.create_task(self._ticker())
                return
            await self._greet()

    async def _greet(self) -> None:
        if self.plan.purpose == "fraud":
            await self._report_fraud()
            return
        await self.set_state("INTRO")
        intro = {"verify": "O_INTRO", "wages": "O_INTRO_EMPLOYER", "family": "O_INTRO_FAMILY"}[self.plan.purpose]
        await self.say(intro)
        await self.set_state("ASK")
        await self._ask()
        await self.set_state("LISTEN")
        self.last_heard = time.monotonic()
        if not self._tick_task or self._tick_task.done():
            self._tick_task = asyncio.create_task(self._ticker())

    async def _report_fraud(self) -> None:
        """A bank person answered: one checked sentence about the payment, then the customer is
        joined in (phone) or told to call (browser). Roko asks nothing and agrees to nothing."""
        await self.set_state("INTRO")
        f = self.plan.facts
        when = ""
        if f.get("when"):
            when = f" (आज {f['when']} बजे)" if self.lang == "hi" else f" at {f['when']} today"
        await self.say("O_INTRO_FRAUD", amount=fmt_inr(int(f.get("amount_inr") or 0)), when=when)
        if self.can_join():
            await self.say("O_FRAUD_CONNECTING")
            await self.finish(Heard(answer="need_person"), reason="done", say_bye=False)
            return
        await self.say("O_FRAUD_THEY_CALL")
        await self.finish(Heard(answer="need_person"), reason="told", say_bye=False)

    # ---------- phone menus ----------

    async def _menu(self, text: str) -> None:
        """A prompt heard while Roko is still in a company's phone menu."""
        from . import ivr
        p = ivr.read(text)
        self.transcript.append({"who": "office", "text": text, "act": "menu:" + p.kind})
        await self.emit("office_heard", {"who": "office", "text": text, "act": "menu:" + p.kind, "answer": None})
        if p.kind == "human":
            await self.emit("office_menu", {"state": "person", "detail": "A person answered."})
            if self.plan.purpose == "fraud":
                await self._greet()
                return
            h = await hear(text, "family_check" if self.plan.qkind == "family_check" else self.plan.purpose, self.plan.question_en, self.case.now())
            await self._greet()
            if h.act in ("secret", "who") or h.answer not in (None, "unclear"):
                await self._decide(text, h)     # they opened with something that needs an answer (an OTP ask, "who is this?")
            return
        if p.kind == "hold":
            await self.set_state("MENU_HOLD")
            await self.emit("office_menu", {"state": "hold", "detail": "On hold for a person."})
            return
        if p.kind == "input":
            self.menu_inputs += 1
            if self.menu_inputs == 2 and "0" not in self.menu_done:
                await self.press("0", "the menu wants an account number; trying 0 for a person")
            elif self.menu_inputs >= 3:
                await self.finish(Heard(answer="need_person"), reason="menu_needs_account", say_bye=False)
            return
        pick = ivr.choose(p, self.lang, self.menu_done, self.plan.purpose)
        if pick:
            key, why = pick
            self.menu_done.add("lang" if why == "lang" else key)
            await self.press(key, "language" if why == "lang" else why)
            return
        self.menu_waits += 1
        if self.menu_waits >= 3:
            if "0" not in self.menu_done:
                self.menu_waits = 0
                await self.press("0", "no option for a person; trying 0")
            else:
                await self.finish(Heard(answer="need_person"), reason="menu_no_way_through", say_bye=False)

    async def press(self, key: str, why: str) -> None:
        """Send a key tone. On a phone call, Twilio plays it (out of band) and reconnects the stream."""
        self.presses += 1
        self.menu_done.add(key)
        await self.set_state("MENU")
        self.transcript.append({"who": "roko", "text": f"(pressed {key})", "key": "O_DTMF", "gloss": why})
        await self.emit("office_dtmf", {"key": key, "why": why})
        if self.presses > 8:
            await self.finish(Heard(answer="need_person"), reason="menu_too_deep", say_bye=False)
            return
        if self.leg == "phone" and self.twilio_sid:
            from . import dialer
            try:
                await dialer.send_digits(self, key)
            except Exception as e:
                log.warning("could not send key tones: %r", e)
                self.reconnecting = False

    async def _ask(self) -> None:
        text = self._q()
        chk = check_line(text, self.plan.approved_digits())
        if not chk.ok:
            self.blocked += 1
            await self.emit("office_blocked", {"reasons": chk.reasons})
            await self.finish(Heard(answer="unclear"), reason="blocked")
            return
        self.transcript.append({"who": "roko", "text": text, "gloss": self.plan.question_en if self.lang != "en" else None,
                                "key": "O_ASK"})
        audio = None
        if settings.has_tts:
            audio, _c, _v = await tts.synthesize(text, self.lang, "ulaw8k" if self.audio_format == "ulaw8k" else "mp3")
        self.speaking = True
        evt = {"who": "roko", "text": text, "gloss": self.plan.question_en if self.lang != "en" else None,
               "key": "O_ASK", "lang": self.lang, "browser_voice": audio is None}
        if self.play and audio and self.audio_format == "ulaw8k":
            await self.emit("office_say", evt)
            await self.play(audio, f"oc-{self.seq}")
        else:
            await self.emit("office_say", evt, audio=audio if self.leg == "browser" else None)
        if self.leg != "phone":
            self.speaking = False

    async def _ticker(self) -> None:
        """Silence on the line: ask once more, then give up. Hold allows longer."""
        nudged = False
        try:
            while not self.ended:
                await asyncio.sleep(1)
                if self.state in ("MENU", "MENU_HOLD"):
                    quiet = time.monotonic() - self.last_heard
                    if self.state == "MENU" and not self.transcript and quiet > 5:
                        async with self.lock:
                            await self._greet()      # nothing was said: a person picked up and is waiting
                        continue
                    if time.monotonic() - (self.answered_at or self.started) > settings.office_call_seconds or \
                            quiet > (120 if self.state == "MENU_HOLD" else 30):
                        async with self.lock:
                            await self.finish(Heard(answer="need_person"), reason="menu_no_person", say_bye=False)
                        return
                    continue
                if self.speaking or self.state not in ("LISTEN", "HOLD", "REF"):
                    continue
                quiet = time.monotonic() - self.last_heard
                limit = 90 if self.state == "HOLD" else 20
                if quiet > limit:
                    async with self.lock:
                        if self.pending:
                            await self.finish(self.pending, reason="done")
                        else:
                            await self.finish(Heard(answer="unclear"), reason="silence")
                    return
                if quiet > 10 and not nudged and self.state == "LISTEN":
                    nudged = True
                    async with self.lock:
                        await self.say("O_HELLO", question=self._q())
                if time.monotonic() - (self.answered_at or self.started) > settings.office_call_seconds:
                    async with self.lock:
                        await self.finish(self.pending or Heard(answer="unclear"), reason="time_limit")
                    return
        except asyncio.CancelledError:
            pass

    # ---------- the other side speaks ----------

    async def on_text(self, text: str, source: str = "typed") -> None:
        text = (text or "").strip()
        if not text:
            return
        self.last_heard = time.monotonic()
        async with self.lock:
            if self.ended:
                return
            if self.state == "RINGING":
                return
            if self.state in ("MENU", "MENU_HOLD"):
                await self._menu(text)
                return
            now = self.case.now()
            h = await hear(text, "family_check" if self.plan.qkind == "family_check" else self.plan.purpose, self.plan.question_en, now)
            if h.language in ("hi", "en") and h.language != self.lang and len(text.split()) >= 3:
                self.lang = h.language
            entry = {"who": "office", "text": text, "gloss": h.gloss_en, "answer": h.answer, "act": h.act,
                     "source": source, "heard_by": h.source}
            self.transcript.append(entry)
            self.heard.append(h.to_dict())
            await self.emit("office_heard", {k: v for k, v in entry.items() if k != "who"} | {"who": "office"})
            await self._decide(text, h)

    async def _decide(self, text: str, h: Heard) -> None:
        if self.state == "REF":
            ref = h.reference or reference_in(text)
            v = self.pending or Heard(answer="unclear")
            v.reference = v.reference or ref
            await self.finish(v, reason="done")
            return
        if h.act == "who":
            await self.say("O_WHO", question=self._q())
            await self.set_state("LISTEN")
            return
        if h.act == "secret":
            await self.say("O_CANT_SHARE")
            await self.finish(Heard(answer="need_person", reference=h.reference), reason="done", say_bye=not self.can_join())
            return
        if h.act == "pay":
            await self.say("O_CANT_AGREE", question=self._q())
            return
        if h.answer == "need_person":
            if not self.can_join():
                await self.say("O_CANT_SHARE")
            await self.finish(h, reason="done")
            return
        if h.answer == "unclear":
            if h.act == "hold":
                await self.say("O_HOLD_OK")
                await self.set_state("HOLD")
                return
            self.clarify += 1
            if self.clarify > MAX_CLARIFY:
                await self.finish(h, reason="done")
                return
            if self.plan.purpose == "wages":
                await self.say("O_CLARIFY_WAGES")
            else:
                await self.say("O_CLARIFY", question=self._q())
            await self.set_state("LISTEN")
            return
        # a usable answer
        if self.plan.purpose == "verify" and not h.reference and not self.asked_ref:
            self.asked_ref = True
            self.pending = h
            await self.say("O_REF_ASK")
            await self.set_state("REF")
            return
        await self.finish(h, reason="done")

    async def finish(self, h: Heard, reason: str, say_bye: bool = True) -> None:
        if self.ended:
            return
        join = (self.state != "RINGING" and reason == "done" and self.can_join()
                and ((self.plan.purpose == "family" and h.answer == "yes") or h.answer == "need_person"))
        if join:
            # stay on the line: the person is about to be joined to this call
            if self.plan.purpose != "fraud":       # the fraud report already said so
                await self.say("O_CONNECTING" if self.plan.purpose == "family" else "O_BRING_PERSON")
        elif say_bye and self.state not in ("RINGING",):
            await self.say("O_BYE")
        self.ended = True
        self.verdict = {"answer": h.answer, "amount_inr": h.amount_inr, "reference": h.reference,
                        "promised_date": h.promised_date, "reason": reason, "office": self.plan.office_name,
                        "number": self.plan.number_display, "qkind": self.plan.qkind, "purpose": self.plan.purpose,
                        "heard_by": h.source, "at": self.case.now().isoformat(timespec="minutes"), "join": join}
        self.state = "ENDED"
        rec = self.public()
        self.case.calls = [c for c in self.case.calls if c.get("id") != self.id] + [rec]
        C.save(self.case)
        await self.emit("office_verdict", {"verdict": self.verdict, "call": rec})
        for t in (self._ring_task, self._tick_task):
            if t and t is not asyncio.current_task():
                t.cancel()
        if self.hangup_leg and not join:
            asyncio.create_task(self._hangup_soon())
        if self.on_done:
            asyncio.create_task(self.on_done(self))
        asyncio.get_running_loop().call_later(1800, lambda: OFFICE_CALLS.pop(self.id, None))

    async def _hangup_soon(self) -> None:
        await asyncio.sleep(0.5 if self.leg == "browser" else 6)
        try:
            if self.hangup_leg:
                await self.hangup_leg()
        except Exception:
            pass

    async def on_audio(self, audio: bytes, mime: str = "audio/wav", rate: int = 16000) -> None:
        self.last_heard = time.monotonic()
        tr = await stt.transcribe(audio, mime, rate, lang_hint=self.lang)
        if tr and tr.text and tr.confidence >= 0.3:
            await self.on_text(tr.text, source="stt")

    async def on_phone_audio(self, ulaw: bytes) -> None:
        await self.on_audio(wav_bytes(ulaw_to_pcm16(ulaw), 8000), "audio/wav", 8000)

    async def machine_answered(self) -> None:
        """A voicemail or fax picked up. Roko leaves no message: it hangs up and says nobody answered.
        A person who already gave an answer keeps it (a long greeting can look like a machine)."""
        async with self.lock:
            if self.ended or self.pending:
                return
            await self.finish(Heard(answer="no_answer"), reason="voicemail", say_bye=False)
        if self.hangup_leg:
            await self.hangup_leg()

    async def hung_up(self) -> None:
        """The other side left."""
        async with self.lock:
            if not self.ended:
                await self.finish(self.pending or Heard(answer="no_answer" if self.state == "RINGING" else "unclear"),
                                  reason="hung_up", say_bye=False)


def ringing() -> list[dict]:
    return [{"id": oc.id, "office": oc.plan.office_name, "purpose": oc.plan.purpose, "first_name": oc.plan.first_name,
             "token": oc.token()} for oc in OFFICE_CALLS.values() if oc.state == "RINGING" and oc.leg == "browser"]

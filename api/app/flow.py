"""The call flow: a fixed state machine that decides every step of a call.

The models only turn speech into text and structured fields (see speech/ and nlu/).
Everything Roko does next is decided here, in plain code, and every line it says comes
from templates.py. That keeps calls predictable, testable and safe to audit.

States: GREET → STORY → SAFETY → ASK ⇄ CONFIRM → CONSENT (→ FIX) → FILE → ACK → END,
with exits from any state to HANDOFF (officer), STOP_SENSITIVE (OTP read out) and the
silence ladder (5 s, 15 s, 30 s).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Optional, Protocol

from . import templates as T
from .banks import display_name
from .models import Complaint, NLUResult, TxnCandidate, mask_msisdn
from .numbers import norm
from .validators import (clean_phone, fmt_inr, group_digits, validate_amount, validate_phone,
                         validate_upi, validate_utr)

IST = timezone(timedelta(hours=5, minutes=30))
CORE = ("amount_inr", "fraud_time", "bank")
IDENTIFIERS = ("transaction_ids", "scammer_upi_id", "scammer_phone")
MAX_TURNS = 30
MAX_TRIES = 2

Emit = Callable[[str, dict], Awaitable[None]]


class Gov(Protocol):
    async def bank_lookup(self, bank: str, msisdn: Optional[str], amount_inr: int, around: datetime,
                          hint: Optional[str] = None) -> list[TxnCandidate]: ...
    async def file_ticket(self, complaint: Complaint) -> dict: ...
    async def send_sms(self, msisdn: str, body: str) -> None: ...
    async def registry(self, identifier: str) -> dict: ...
    async def report(self, identifiers: list[str], call_id: str) -> None: ...


@dataclass
class Say:
    """A template value with separate on-screen and spoken forms, optionally per language."""
    display: Any
    speech: Any = None

    def pick(self, lang: str, spoken: bool) -> str:
        v = self.speech if (spoken and self.speech is not None) else self.display
        if isinstance(v, dict):
            return str(v.get(lang) or (v.get("en") if lang in ("kn", "te", "ta", "bn") else None) or v.get("hi") or next(iter(v.values())))
        return str(v)


# ---------- spoken formats ----------

def spoken_digits(d: str, size: int = 3) -> str:
    """"412789032561" -> "4 1 2, 7 8 9, 0 3 2, 5 6 1": slow and unambiguous for any voice."""
    d = re.sub(r"\D", "", d or "")
    groups = [d[i:i + size] for i in range(0, len(d), size)]
    return ", ".join(" ".join(g) for g in groups)


def spoken_upi(upi: str) -> str:
    local, _, handle = (upi or "").partition("@")
    local = local.replace(".", " dot ").replace("_", " underscore ").replace("-", " dash ")
    local = re.sub(r"(\d)", r" \1 ", local)
    handle = " ".join(handle.upper()) if len(handle) <= 4 else handle
    return re.sub(r"\s+", " ", f"{local} at the rate {handle}").strip()


def spoken_bank(code: Optional[str]) -> str:
    name = display_name(code)
    return name[:-5] if name.endswith(" Bank") else name


def group4(d: str) -> str:
    return group_digits(d, 4)


def _part_of_day(h: int, lang: str) -> str:
    parts = {
        "hi": ["रात", "सुबह", "दोपहर", "शाम", "रात"],
        "mr": ["रात्री", "सकाळी", "दुपारी", "संध्याकाळी", "रात्री"],
    }[lang]
    if h < 5:
        return parts[0]
    if h < 12:
        return parts[1]
    if h < 16:
        return parts[2]
    if h < 20:
        return parts[3]
    return parts[4]


def fmt_clock(dt: datetime) -> str:
    h = dt.hour % 12 or 12
    return f"{h}:{dt.minute:02d}"


def time_say(dt: datetime) -> Say:
    """Clock time as used in "जो शाम 6:10 बजे ... गया"."""
    v = {
        "hi": f"{_part_of_day(dt.hour, 'hi')} {fmt_clock(dt)}",
        "mr": f"{_part_of_day(dt.hour, 'mr')} {fmt_clock(dt)}",
        "en": f"{fmt_clock(dt)} {'am' if dt.hour < 12 else 'pm'}",
    }
    return Say(v)


def when_say(dt: datetime, now: datetime) -> Say:
    """Day plus time, as used in the summary: "आज शाम 6:10 बजे", "yesterday at 9:40 pm"."""
    today = dt.date() == now.date()
    yesterday = dt.date() == (now - timedelta(days=1)).date()
    if today or yesterday:
        hi_day, mr_day, en_day = ("आज", "आज", "today") if today else ("कल", "काल", "yesterday")
    else:
        stamp = dt.strftime("%d %b")
        hi_day = mr_day = en_day = stamp
    v = {
        "hi": f"{hi_day} {_part_of_day(dt.hour, 'hi')} {fmt_clock(dt)} बजे",
        "mr": f"{mr_day} {_part_of_day(dt.hour, 'mr')} {fmt_clock(dt)} वाजता",
        "en": f"{en_day} at {fmt_clock(dt)} {'am' if dt.hour < 12 else 'pm'}",
    }
    return Say(v)


def apply_correction(value: str, corr: dict) -> Optional[str]:
    """Fix only the part the caller corrected: "nahi, aakhri 7 hai" -> last digit becomes 7."""
    digits = re.sub(r"\D", "", value or "")
    new = re.sub(r"\D", "", str(corr.get("value") or ""))
    if not digits or not new or len(new) > len(digits):
        return None
    pos = corr.get("position")
    if pos == "last":
        return digits[: len(digits) - len(new)] + new
    if pos == "first":
        return new + digits[len(new):]
    if isinstance(pos, int) and 1 <= pos <= len(digits) - len(new) + 1:
        return digits[: pos - 1] + new + digits[pos - 1 + len(new):]
    return None


REPEAT_WORDS = ["dobara", "दोबारा", "phir se", "फिर से", "repeat", "kya bola", "क्या बोला", "क्या कहा", "पुन्हा",
                "samjha nahi", "समझा नहीं", "sorry what", "pardon", "say again", "काय म्हणालात"]
FIX_FIELD_WORDS = {
    "amount_inr": ["amount", "paise", "paisa", "पैसे", "रकम", "रक्कम", "rupaye", "रुपये", "kitne", "किती"],
    "fraud_time": ["time", "samay", "समय", "baje", "बजे", "वेळ", "kab", "कब", "कधी"],
    "bank": ["bank", "बैंक", "बँक"],
    "scammer_upi_id": ["upi", "यूपीआई", "id", "आईडी"],
}


class CallFlow:
    """One call. Feed it understood utterances; it emits events and decides the next step."""

    def __init__(self, complaint: Complaint, gov: Gov, emit: Emit,
                 now: Callable[[], datetime] = lambda: datetime.now(IST)):
        self.c = complaint
        self.gov = gov
        self._emit = emit
        self.now = now
        self.state = "GREET"
        self.expecting: Optional[str] = None
        self.confirming: Optional[str] = None
        self.pending: Any = None
        self.candidate: Optional[TxnCandidate] = None
        self.tries: dict[str, int] = {}
        self.asked: set[str] = set()
        self.skipped: set[str] = set()
        self.last_line: Optional[tuple[str, dict]] = None
        self.last_question: Optional[tuple[str, dict]] = None
        self.backchannels = 0
        self.reassured = False
        self.lookup_done = False
        self.slow = False
        self.turns = 0
        self.reasks = 0
        self.ended = False
        self.started_at = now()
        self.answered_at: Optional[datetime] = None
        self.filed_at: Optional[datetime] = None

    # ---------- plumbing ----------

    @property
    def lang(self) -> str:
        return self.c.language

    def expecting_for_nlu(self) -> Optional[str]:
        """What the understanding step should listen for in the next utterance."""
        if self.state == "ASK":
            return self.expecting
        if self.state == "CONFIRM" and self.confirming in ("transaction_ids", "scammer_phone"):
            return self.confirming
        if self.state == "CONFIRM":
            return "confirm"
        if self.state == "SAFETY":
            return "ongoing_contact"
        if self.state == "CONSENT":
            return "consent"
        return None

    async def emit(self, kind: str, payload: dict) -> None:
        await self._emit(kind, payload)

    async def set_state(self, state: str, **extra) -> None:
        self.state = state
        await self.emit("state", {"state": state, **extra})

    async def decide(self, text: str) -> None:
        await self.emit("decision", {"text": text})

    async def flag(self, kind: str, **data) -> None:
        await self.emit("flag", {"kind": kind, **data})

    async def say(self, key: str, question: bool = False, **kw) -> None:
        display = {k: (v.pick(self.lang, False) if isinstance(v, Say) else v) for k, v in kw.items()}
        spoken = {k: (v.pick(self.lang, True) if isinstance(v, Say) else v) for k, v in kw.items()}
        gloss_kw = {k: (v.pick("en", False) if isinstance(v, Say) else v) for k, v in kw.items()}
        text = T.line(key, self.lang, **display)
        speech = T.line(key, self.lang, **spoken)
        gloss = T.gloss(key, **gloss_kw)
        self.last_line = (key, kw)
        if question:
            self.last_question = (key, kw)
        if self.answered_at is None:
            self.answered_at = self.now()
            await self.emit("metric", {"time_to_answer": round((self.answered_at - self.started_at).total_seconds(), 1)})
        await self.emit("say", {"who": "roko", "key": key, "text": text, "speech": speech,
                                "gloss": gloss if self.lang != "en" else None, "lang": self.lang, "slow": self.slow})

    async def set_field(self, name: str, value: Any, status: str) -> None:
        slot = self.c.slot(name)
        slot.value, slot.status = value, status
        await self.emit("field", {"field": name, "value": value, "status": status,
                                  "display": self.display(name, value), "attempts": slot.attempts})

    def display(self, name: str, value: Any) -> str:
        if value is None:
            return ""
        if name == "amount_inr":
            return f"₹{fmt_inr(int(value))}"
        if name == "fraud_time":
            dt = datetime.fromisoformat(value)
            mins = int((self.now() - dt).total_seconds() // 60)
            ago = f"{mins} min ago" if mins < 120 else f"{mins // 60} h ago"
            return f"{dt.strftime('%H:%M')} ({ago})"
        if name == "bank":
            return display_name(value)
        if name == "transaction_ids":
            return group_digits(value, 4)
        if name == "scammer_phone":
            return group_digits(value, 5)
        return str(value)

    def has_identifier(self) -> bool:
        if self.c.matched_txns:
            return True
        return any(self.c.slot(f).status in ("confirmed", "unverified") and self.c.slot(f).value for f in IDENTIFIERS)

    def core_known(self) -> bool:
        return all(self.c.slot(f).status in ("heard", "confirmed") for f in CORE)

    def fraud_dt(self) -> Optional[datetime]:
        v = self.c.fraud_time.value
        return datetime.fromisoformat(v) if v else None

    def _try(self, key: str) -> int:
        self.tries[key] = self.tries.get(key, 0) + 1
        return self.tries[key]

    # ---------- entry points ----------

    async def start(self) -> None:
        await self.set_state("GREET")
        await self.say("GREET", question=True)
        await self.set_state("STORY")

    async def on_utterance(self, text: str, nlu: NLUResult) -> None:
        if self.ended:
            return
        self.turns += 1
        words = len(text.split())
        if nlu.language in ("hi", "en", "mr") and words >= 2 and nlu.language != self.c.language:
            self.c.language = nlu.language
            await self.emit("language", {"language": nlu.language})
            await self.decide(f"Caller is speaking {T.LANG_BCP47[nlu.language]}; replying in it")

        if nlu.sensitive:
            await self.flag("sensitive", what=nlu.sensitive)
            await self.decide(f"{nlu.sensitive.upper()} being read out: stopped, removed from the transcript, never sent to a model")
            await self.say("STOP_SENSITIVE")
            await self.repeat_question()
            return
        if nlu.threat:
            await self.handoff("threat_or_extortion")
            return
        if nlu.intent == "ask_human":
            await self.handoff("caller_asked_for_officer")
            return
        if nlu.distress >= 0.6 and not self.slow:
            self.slow = True
            await self.flag("distress", score=nlu.distress)
            await self.decide("Caller sounds distressed: slower voice, shorter sentences")
        if nlu.intent in ("unclear", "off_topic") and any(w in norm(text) for w in REPEAT_WORDS):
            await self.repeat_last()
            return
        if self.turns > MAX_TURNS:
            await self.handoff("call_too_long")
            return

        handler = getattr(self, f"_in_{self.state.lower()}", None)
        if handler is None:
            return
        await handler(text, nlu)

    async def on_silence(self, seconds: int) -> None:
        if self.ended:
            return
        if seconds >= 30:
            await self.save_partial("silence")
            await self.say("SILENCE_END")
            await self.end("silence")
        elif seconds >= 15:
            await self.say("SILENCE_2")
        elif seconds >= 5:
            await self.say("SILENCE_1")

    async def time_up(self) -> None:
        if self.ended:
            return
        await self.save_partial("time_limit")
        await self.say("TIME_UP")
        await self.say("GOODBYE")
        await self.end("time_limit")

    # ---------- states ----------

    async def _in_story(self, text: str, nlu: NLUResult) -> None:
        self.c.story_original = f"{self.c.story_original} {text}".strip()
        heard = await self.absorb(nlu)
        substantive = bool(heard) or len(text.split()) >= 12
        if not substantive and self.backchannels < 2:
            self.backchannels += 1
            await self.say("BACKCHANNEL")
            return
        if nlu.ongoing_contact:
            self.c.ongoing_contact = True
            await self.flag("ongoing_contact")
        if not self.reassured:
            self.reassured = True
            await self.say("REASSURE")
        if self.c.ongoing_contact:
            await self.say("SAFETY_YES")
            await self.next_step()
            return
        await self.set_state("SAFETY")
        await self.say("SAFETY_Q", question=True)

    async def _in_safety(self, text: str, nlu: NLUResult) -> None:
        await self.absorb(nlu)
        answer = nlu.ongoing_contact
        if answer is None and nlu.intent in ("yes", "no"):
            answer = nlu.intent == "yes"
        if answer:
            self.c.ongoing_contact = True
            await self.flag("ongoing_contact")
            await self.decide("Scammer still in contact: told caller to hang up and share nothing")
            await self.say("SAFETY_YES")
        elif answer is False:
            self.c.ongoing_contact = False
        await self.next_step()

    async def _in_ask(self, text: str, nlu: NLUResult) -> None:
        f = self.expecting
        unknown = nlu.fields.get("unknown") in (f, "scammer") or (
            nlu.intent == "no" and f in ("transaction_ids", "scammer") and not nlu.fields)
        if unknown and f in ("transaction_ids", "scammer"):
            self.skipped.add(f)
            await self.decide(f"Caller doesn't have the {'UTR' if f == 'transaction_ids' else 'scammer ID'}; moving on")
            await self.say("OK")
            await self.next_step()
            return
        await self.absorb(nlu, skip_digits=True)

        if f in CORE:
            if self.c.slot(f).status != "missing":
                await self.next_step()
            else:
                await self.reask(f, "unclear")
            return

        if f == "transaction_ids":
            value = nlu.fields.get("transaction_ids")
            if not value:
                await self.reask(f, "unclear")
                return
            ok, err = validate_utr(value)
            if not ok:
                self.pending = value
                await self.reask(f, "invalid", n=len(re.sub(r"\D", "", value)))
                return
            await self.readback("transaction_ids", value)
            return

        if f == "scammer":
            upi = nlu.fields.get("scammer_upi_id")
            phone = nlu.fields.get("scammer_phone")
            if upi and validate_upi(upi)[0]:
                await self.readback("scammer_upi_id", upi)
            elif phone:
                ok, _ = validate_phone(phone)
                if ok:
                    await self.readback("scammer_phone", clean_phone(phone))
                else:
                    self.pending = phone
                    await self.reask("scammer_phone", "invalid")
            else:
                await self.reask("scammer", "unclear")

    async def _in_confirm(self, text: str, nlu: NLUResult) -> None:
        if self.confirming == "match":
            await self._confirm_match(nlu)
            return
        f = self.confirming
        slot = self.c.slot(f)
        if nlu.intent == "yes":
            await self.set_field(f, self.pending, "confirmed")
            await self.decide(f"Caller confirmed {self.field_name(f)} on read-back")
            await self.check_registry(self.pending)
            await self.next_step()
            return
        if nlu.intent == "correction" and nlu.correction:
            fixed = apply_correction(self.pending, nlu.correction) if f != "scammer_upi_id" else None
            if fixed:
                slot.attempts += 1
                await self.decide(f"Correction applied to {self.field_name(f)}: {nlu.correction.get('position')} → {nlu.correction.get('value')}")
                await self.readback(f, fixed)
                return
        new = nlu.fields.get(f)
        if new and re.sub(r"\W", "", str(new)) != re.sub(r"\W", "", str(self.pending)):
            slot.attempts += 1
            valid = {"transaction_ids": validate_utr, "scammer_phone": validate_phone,
                     "scammer_upi_id": validate_upi}[f](new)[0]
            if valid:
                await self.readback(f, clean_phone(new) if f == "scammer_phone" else new)
                return
        if nlu.intent in ("no", "correction"):
            slot.attempts += 1
            if slot.attempts >= MAX_TRIES:
                await self.set_field(f, self.pending, "unverified")
                await self.decide(f"{self.field_name(f)} still not confirmed after {slot.attempts} tries: marked unverified for the officer")
                await self.say("MOVE_ON")
                await self.next_step()
                return
            self.reasks += 1
            await self.emit("metric", {"reasks": self.reasks})
            await self.set_state("ASK", expecting=self._ask_key(f))
            self.expecting = self._ask_key(f)
            await self.say(f"ASK_{self._ask_key(f)}", question=True)
            return
        # Neither yes nor no: say what we heard once more.
        if self._try(f"confirm:{f}") > MAX_TRIES:
            await self.set_field(f, self.pending, "unverified")
            await self.say("MOVE_ON")
            await self.next_step()
            return
        await self.say("UNCLEAR")
        await self.readback(f, self.pending)

    async def _confirm_match(self, nlu: NLUResult) -> None:
        cand = self.candidate
        if nlu.intent == "yes" and cand:
            self.c.matched_txns = [cand]
            at = datetime.fromisoformat(cand.at)
            await self.set_field("amount_inr", cand.amount_inr, "confirmed")
            await self.set_field("fraud_time", at.isoformat(timespec="minutes"), "confirmed")
            await self.set_field("bank", self.c.bank.value, "confirmed")
            await self.set_field("transaction_ids", cand.ref, "confirmed")
            if "@" in cand.beneficiary:
                await self.set_field("scammer_upi_id", cand.beneficiary, "confirmed")
            await self.emit("match", {"status": "confirmed", "candidate": cand.model_dump()})
            await self.decide("Caller said yes: the bank's own transaction record is now the complaint's evidence; no digits dictated")
            await self.check_registry(cand.beneficiary)
            await self.next_step()
            return
        if nlu.intent in ("no", "correction") or self._try("confirm:match") > 1:
            self.candidate = None
            await self.emit("match", {"status": "rejected"})
            await self.decide("No confirmed bank match: falling back to the UTR from the bank's SMS")
            await self.absorb(nlu)
            await self.ask("transaction_ids")
            return
        await self.say("UNCLEAR")
        await self.say_match(cand)

    async def _in_consent(self, text: str, nlu: NLUResult) -> None:
        changed = await self.absorb(nlu)
        if nlu.intent == "yes" and not changed:
            await self.file()
            return
        if changed:
            await self.after_change(changed)
            return
        if nlu.intent in ("no", "correction"):
            await self.fix_from_words(text)
            return
        if self._try("consent") > MAX_TRIES:
            await self.handoff("no_clear_consent")
            return
        await self.say("UNCLEAR")
        await self.ask_consent()

    async def _in_fix(self, text: str, nlu: NLUResult) -> None:
        changed = await self.absorb(nlu)
        if changed:
            await self.after_change(changed)
            return
        await self.fix_from_words(text, asked=True)

    async def _in_handoff(self, text: str, nlu: NLUResult) -> None:  # call is ending
        return

    async def _in_greet(self, text: str, nlu: NLUResult) -> None:
        await self._in_story(text, nlu)

    # ---------- steps ----------

    async def next_step(self) -> None:
        """The one place that decides what to ask next."""
        for f in CORE:
            if self.c.slot(f).status == "missing" and f not in self.skipped:
                await self.ask(f)
                return
        missing_core = [f for f in CORE if self.c.slot(f).status == "missing"]
        if not missing_core and not self.c.matched_txns and not self.lookup_done:
            self.lookup_done = True
            await self.bank_lookup()
            return
        if not self.has_identifier():
            for f in IDENTIFIERS:
                slot = self.c.slot(f)
                if slot.status == "heard" and slot.value:
                    await self.readback(f, slot.value)
                    return
            if "transaction_ids" not in self.asked and "transaction_ids" not in self.skipped:
                await self.ask("transaction_ids")
                return
            if "scammer" not in self.asked and "scammer" not in self.skipped:
                await self.ask("scammer")
                return
        if missing_core:
            await self.handoff("missing_" + "_".join(missing_core))
            return
        if not self.has_identifier():
            await self.handoff("no_transaction_identifier")
            return
        await self.ask_consent()

    def _ask_key(self, f: str) -> str:
        return "scammer" if f in ("scammer_upi_id", "scammer_phone") else f

    def field_name(self, f: str) -> str:
        return {"amount_inr": "amount", "fraud_time": "time", "bank": "bank", "transaction_ids": "UTR",
                "scammer_upi_id": "scammer UPI ID", "scammer_phone": "scammer phone", "scammer": "scammer ID"}.get(f, f)

    async def ask(self, f: str) -> None:
        self.expecting = f
        self.asked.add(f)
        await self.set_state("ASK", expecting=f)
        await self.say(f"ASK_{f}", question=True)

    async def reask(self, f: str, why: str, n: Optional[int] = None) -> None:
        key = self._ask_key(f)
        tries = self._try(f"ask:{key}")
        self.reasks += 1
        await self.emit("metric", {"reasks": self.reasks})
        if tries >= MAX_TRIES:
            if key in IDENTIFIERS or key == "scammer":
                target = f if f in IDENTIFIERS else None
                if target and self.pending:
                    self.c.slot(target).attempts = tries
                    await self.set_field(target, re.sub(r"\s", "", str(self.pending)), "unverified")
                    await self.decide(f"{self.field_name(target)} failed format checks twice: saved as unverified; filing does not wait")
                else:
                    self.skipped.add(key)
                    await self.decide(f"Couldn't get the {self.field_name(key)} after {tries} tries: moving on")
                await self.say("MOVE_ON")
                await self.next_step()
                return
            if key in CORE and tries >= MAX_TRIES + 1:
                self.skipped.add(key)
                await self.decide(f"Couldn't get the {self.field_name(key)}: an officer will follow up")
                await self.next_step()
                return
        if why == "invalid":
            if f == "transaction_ids":
                await self.say("INVALID_transaction_ids", n=n or 0)
            else:
                await self.say(f"INVALID_{f}" if f in ("scammer_phone", "scammer_upi_id", "amount_inr") else "UNCLEAR")
            await self.decide(f"{self.field_name(f)} failed the format check ({'%d digits' % n if n else 'format'}): asked again")
            if f in ("transaction_ids", "scammer_phone"):
                await self.say("KEYPAD")
        else:
            await self.say("UNCLEAR")
            await self.say(f"ASK_{key}", question=True)
            await self.decide(f"Didn't catch the {self.field_name(key)}: asked for that one detail again")
        self.expecting = key
        if self.state != "ASK":
            await self.set_state("ASK", expecting=key)

    async def readback(self, f: str, value: Any) -> None:
        self.confirming = f
        self.pending = value
        slot = self.c.slot(f)
        await self.set_field(f, value, "heard")
        await self.set_state("CONFIRM", confirming=f)
        if f == "scammer_upi_id":
            await self.say("READBACK_upi", question=True, upi=Say(value, spoken_upi(value)))
        elif f == "amount_inr":
            await self.say("READBACK_amount_inr", question=True, amount=fmt_inr(int(value)))
        else:
            await self.say("READBACK_digits", question=True,
                           digits=Say(", ".join(group_digits(value, 3).split()), spoken_digits(value)))
        slot.attempts = slot.attempts  # attempts change only on a "no" or a correction

    async def bank_lookup(self) -> None:
        await self.say("LOOKUP")
        amount = int(self.c.amount_inr.value)
        around = self.fraud_dt() or self.now()
        await self.decide("Amount, time and bank known: asking the bank to find the debit (registered mobile + amount + time)")
        await self.emit("match", {"status": "searching", "query": {
            "bank": self.c.bank.value, "msisdn": mask_msisdn(self.c.caller_msisdn), "amount_inr": amount,
            "around": around.isoformat(timespec="minutes")}})
        try:
            cands = await self.gov.bank_lookup(self.c.bank.value, self.c.caller_msisdn, amount, around,
                                               hint=self.c.scammer_upi_id.value)
        except Exception as e:  # the bank being down must never block filing
            await self.decide(f"Bank lookup failed ({type(e).__name__}): falling back to the UTR")
            cands = []
        if not cands:
            await self.emit("match", {"status": "none"})
            await self.say("NO_MATCH")
            await self.next_step()
            return
        cands.sort(key=lambda c: abs((datetime.fromisoformat(c.at) - around).total_seconds()))
        self.candidate = cands[0]
        await self.emit("match", {"status": "found", "candidates": [c.model_dump() for c in cands], "candidate": self.candidate.model_dump()})
        await self.decide(f"Bank found ₹{fmt_inr(self.candidate.amount_inr)} at {self.candidate.at[11:16]} to {self.candidate.beneficiary}: asking for one yes")
        self.confirming = "match"
        await self.set_state("CONFIRM", confirming="match")
        await self.say_match(self.candidate)

    async def say_match(self, cand: TxnCandidate) -> None:
        at = datetime.fromisoformat(cand.at)
        payee = cand.beneficiary
        await self.say("BANK_MATCH", question=True, amount=fmt_inr(cand.amount_inr), time=time_say(at),
                       payee=Say(payee, spoken_upi(payee) if "@" in payee else payee))

    async def check_registry(self, identifier: Any) -> None:
        if not identifier or not isinstance(identifier, str):
            return
        try:
            info = await self.gov.registry(identifier)
        except Exception:
            return
        if info and info.get("reports_last_hour", 0) > 0:
            await self.emit("registry", {"identifier": identifier, **info})
            await self.decide(f"{identifier} already reported {info['reports_last_hour']} time(s) in the last hour: flagged as a repeat scammer ID")

    async def ask_consent(self) -> None:
        await self.set_state("CONSENT")
        dt = self.fraud_dt() or self.now()
        payee = self.c.scammer_upi_id.value or (self.c.scammer_phone.value if self.c.scammer_phone.status != "missing" else None)
        payee_disp = payee or ""
        payee_sp = (spoken_upi(payee) if payee and "@" in payee else spoken_digits(payee, 5) if payee else "")
        await self.say(
            "SUMMARY_CONSENT", question=True,
            when=when_say(dt, self.now()), bank=spoken_bank(self.c.bank.value), amount=fmt_inr(int(self.c.amount_inr.value)),
            payee_hi=Say(f" {payee_disp} को " if payee else " ", f" {payee_sp} को " if payee else " "),
            payee_en=Say(f", to {payee_disp}" if payee else "", f", to {payee_sp}" if payee else ""),
            payee_mr=Say(f" {payee_disp} ला " if payee else " ", f" {payee_sp} ला " if payee else " "),
        )

    async def fix_from_words(self, text: str, asked: bool = False) -> None:
        s = norm(text)
        for f, words in FIX_FIELD_WORDS.items():
            if any(w in s for w in words):
                await self.decide(f"Caller says the {self.field_name(f)} is wrong: asking for it again")
                self.c.matched_txns = [] if f in CORE else self.c.matched_txns
                await self.set_field(f, None, "missing")
                self.skipped.discard(f)
                if f in CORE:
                    self.lookup_done = False
                await self.ask(self._ask_key(f) if f != "scammer_upi_id" else "scammer")
                return
        if asked and self._try("fix") > MAX_TRIES:
            await self.handoff("caller_disputes_summary")
            return
        await self.set_state("FIX")
        await self.say("ASK_FIX", question=True)

    async def after_change(self, changed: list[str]) -> None:
        await self.decide(f"Caller corrected {', '.join(self.field_name(f) for f in changed)}: summarising again")
        if any(f in CORE for f in changed) and self.c.matched_txns:
            self.c.matched_txns = []
            self.lookup_done = False
            await self.emit("match", {"status": "rejected"})
        await self.next_step()

    async def file(self) -> None:
        now = self.now()
        self.c.consent_at = now.isoformat(timespec="seconds")
        await self.emit("consent", {"at": self.c.consent_at})
        await self.decide("Spoken consent recorded: filing the complaint and requesting a hold")
        for f in CORE:
            if self.c.slot(f).status == "heard":
                await self.set_field(f, self.c.slot(f).value, "confirmed")
        await self.set_state("FILE")
        await self.say("FILING")
        self.c.summary_en = self.summary()
        await self.emit("ticket", {"status": "submitting", "summary_en": self.c.summary_en})
        try:
            res = await self.gov.file_ticket(self.c)
        except Exception as e:
            await self.decide(f"Ticket system error ({type(e).__name__}): handing to an officer with everything collected")
            await self.handoff("ticket_system_down")
            return
        self.c.ack_no = res["ack_no"]
        self.filed_at = self.now()
        ttf = round((self.filed_at - self.started_at).total_seconds(), 1)
        await self.emit("ticket", {"status": res.get("status", "lien_requested"), "ack_no": self.c.ack_no,
                                   "summary_en": self.c.summary_en, "banks": res.get("banks", [])})
        await self.emit("metric", {"time_to_file": ttf})
        body = T.SMS["ACK"].format(ack=group4(self.c.ack_no), amount=fmt_inr(int(self.c.amount_inr.value)),
                                   bank=display_name(self.c.bank.value))
        await self.sms(body)
        ids = [v for v in (self.c.scammer_upi_id.value, self.c.scammer_phone.value) if v]
        if ids:
            try:
                await self.gov.report(ids, self.c.call_id)
            except Exception:
                pass
        await self.set_state("ACK")
        await self.say("ACK", ack=Say(group4(self.c.ack_no), spoken_digits(self.c.ack_no, 4)))
        if res.get("status") == "registered":
            await self.decide("No hold asked for: the bank didn't confirm the payment (caller's word only)")
            await self.say("ACK_NO_HOLD")
        await self.say("NEXT_STEPS")
        await self.say("GOODBYE")
        await self.end("filed")

    async def sms(self, body: str) -> None:
        to = self.c.callback_number.value or self.c.caller_msisdn or "browser"
        try:
            await self.gov.send_sms(to, body)
        except Exception:
            pass
        await self.emit("sms", {"to": mask_msisdn(to), "body": body})

    async def save_partial(self, reason: str) -> None:
        self.c.summary_en = self.summary()
        await self.decide(f"Call ending ({reason}): partial complaint saved for an officer")
        await self.sms(T.SMS["PARTIAL"].format(ref=self.c.call_id[-6:].upper()))

    async def handoff(self, reason: str) -> None:
        if self.ended:
            return
        self.c.handoff_reason = reason
        self.c.summary_en = self.summary()
        await self.flag("handoff", reason=reason)
        # Only say "connecting you" when a person's phone will actually ring (phone calls with
        # HANDOFF_NUMBER set). Otherwise say plainly that nobody is on duty and the case is saved.
        can = getattr(self, "can_transfer", None)
        live = bool(can and can())
        await self.set_state("HANDOFF", reason=reason)
        await self.say("HANDOFF" if live else "HANDOFF_SAVED")
        await self.emit("handoff", {"reason": reason, "summary_en": self.c.summary_en, "transfer": live})
        if live and await self.transfer(self.c.summary_en):
            await self.decide(f"Put through to a person ({reason.replace('_', ' ')}); their phone heard the summary first")
        else:
            await self.decide(f"Saved for an officer ({reason.replace('_', ' ')}) with the full summary")
            if live:
                await self.say("HANDOFF_SAVED")
        await self.end("handoff")

    async def end(self, reason: str) -> None:
        self.ended = True
        await self.set_state("END", reason=reason)
        await self.emit("call_ended", {"reason": reason, "complaint": self.c.public()})

    async def repeat_question(self) -> None:
        if self.last_question:
            key, kw = self.last_question
            await self.say(key, question=True, **kw)

    async def repeat_last(self) -> None:
        if self.last_line:
            key, kw = self.last_line
            await self.say(key, **kw)

    # ---------- merging what was heard ----------

    async def absorb(self, nlu: NLUResult, skip_digits: bool = False) -> list[str]:
        """Copy validated fields into the complaint. Returns the fields that changed."""
        f = nlu.fields
        changed: list[str] = []

        async def put(name: str, value: Any) -> None:
            slot = self.c.slot(name)
            if slot.value == value and slot.status != "missing":
                return
            if slot.status == "confirmed" and self.state not in ("CONSENT", "FIX"):
                return
            await self.set_field(name, value, "heard")
            changed.append(name)

        if f.get("amount_inr") is not None and validate_amount(f["amount_inr"])[0]:
            await put("amount_inr", int(f["amount_inr"]))
        if f.get("fraud_time"):
            try:
                dt = datetime.fromisoformat(f["fraud_time"])
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=IST)
                if self.now() - timedelta(days=30) <= dt <= self.now() + timedelta(minutes=5):
                    await put("fraud_time", dt.isoformat(timespec="minutes"))
            except (TypeError, ValueError):
                pass
        if f.get("bank"):
            await put("bank", f["bank"])
        if f.get("fraud_type") and self.c.fraud_type.status == "missing":
            await self.set_field("fraud_type", f["fraud_type"], "heard")
        if f.get("scammer_upi_id") and validate_upi(f["scammer_upi_id"])[0] and self.state not in ("ASK", "CONFIRM"):
            await put("scammer_upi_id", f["scammer_upi_id"].lower())
        if not skip_digits and self.state not in ("ASK", "CONFIRM"):
            if f.get("transaction_ids") and validate_utr(f["transaction_ids"])[0]:
                await put("transaction_ids", re.sub(r"\D", "", f["transaction_ids"]))
            if f.get("scammer_phone") and validate_phone(f["scammer_phone"])[0]:
                await put("scammer_phone", clean_phone(f["scammer_phone"]))
        if changed:
            await self.decide("Heard " + ", ".join(f"{self.field_name(n)} {self.display(n, self.c.slot(n).value)}" for n in changed)
                              + f" (via {nlu.source})")
        return [n for n in changed if n in CORE or n in IDENTIFIERS]

    def summary(self) -> str:
        c = self.c
        parts = []
        if c.amount_inr.value:
            parts.append(f"₹{fmt_inr(int(c.amount_inr.value))} debited")
        if c.bank.value:
            parts.append(f"from {display_name(c.bank.value)}")
        dt = self.fraud_dt()
        if dt:
            parts.append(f"at {dt.strftime('%H:%M on %d %b')}")
        if c.scammer_upi_id.value:
            parts.append(f"to {c.scammer_upi_id.value}")
        elif c.scammer_phone.value:
            parts.append(f"to phone {c.scammer_phone.value}")
        line = " ".join(parts) or "Details incomplete"
        notes = []
        if c.matched_txns:
            notes.append(f"bank-matched txn {c.matched_txns[0].ref} confirmed by caller")
        elif c.transaction_ids.value:
            notes.append(f"UTR {c.transaction_ids.value} ({c.transaction_ids.status})")
        if c.fraud_type.value:
            notes.append(f"type: {c.fraud_type.value.replace('_', ' ')}")
        if c.ongoing_contact:
            notes.append("scammer was still in contact")
        if c.handoff_reason:
            notes.append(f"handoff: {c.handoff_reason.replace('_', ' ')}")
        tail = "; ".join(notes)
        return line + (". " + tail[:1].upper() + tail[1:] + "." if notes else ".")

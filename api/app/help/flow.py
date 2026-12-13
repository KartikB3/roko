"""The help line: one call, four situations, and Roko calling the real office for the person.

  STORY ─┬─ is_this_real → (sender?) → (account detail?) → (name) → CONSENT → CALLING → verdict
         ├─ owe_me       → employer → their phone → amount and month → (name) → CONSENT → CALLING → follow-up
         ├─ threatened   → known answer → still on the call? → family member → (name) → CONSENT → CALLING
         └─ money_gone   → hands the call to the report flow (flow.py), which files with the bank

Nothing is dialled until the person has heard exactly who Roko will call, on which number and
from which official page, what it will say and what it will not, and said yes. Every line
here comes from help/lines.py; code decides every step.
"""
from __future__ import annotations

import asyncio
import re
import logging
from datetime import date, datetime, timedelta
from typing import Any, Awaitable, Callable, Optional
from urllib.parse import urlparse

from .. import access, directory
from .. import templates as T
from ..config import settings
from ..validators import fmt_inr
from . import cases as C
from ..nlu import rules
from . import lines as L
from .understand import DONE_WORDS, Said, _has, is_meta, norm, pay_first

log = logging.getLogger("roko.help")

Emit = Callable[[str, dict], Awaitable[None]]


def family_scam(text: str) -> bool:
    """The family-in-trouble pattern of the message checker, on what the person said."""
    from ..check.rules import extract, run
    try:
        return any(c.id == "family_emergency" and c.status == "fail" for c in run(extract(text)))
    except Exception:
        return False

QKIND_FOR_KIND = {
    "electricity": ("pending_dues", "sender_general"),
    "bank": ("kyc", "kyc_general"),
    "post": ("parcel", "parcel_general"),
    "telecom": (None, "sim_general"),
    "shop": (None, "shop_general"),
}


def site_of(url: Optional[str]) -> str:
    try:
        host = urlparse(url or "").netloc
        return host.removeprefix("www.") or "their official site"
    except Exception:
        return "their official site"


def spoken_phone(p: str) -> str:
    return f"{p[:5]} {p[5:]}" if len(p) == 10 else p


def masked_phone(p: str) -> str:
    return f"{p[:2]}••• ••{p[-3:]}" if len(p) == 10 else p


def fmt_date(d: date, lang: str) -> str:
    if lang in ("en", "ta", "bn"):           # Tamil and Bengali (beta): dates in English
        return d.strftime("%-d %B")
    if lang in L.SOUTH_LANGS:
        return f"{L.month_name(d.month, lang)} {d.day}"
    return f"{d.day} {L.month_name(d.month, lang)}"


RETRY_TASKS: set[asyncio.Task] = set()   # keeps scheduled retries alive until they run


class HelpFlow:
    kind = "help"

    def __init__(self, case: C.Case, emit: Emit, *, lock: asyncio.Lock,
                 dial: Callable[..., Awaitable[Any]],
                 on_switch: Optional[Callable[[str], Awaitable[None]]] = None,
                 sms: Optional[Callable[[str, str], Awaitable[None]]] = None,
                 call_back: Optional[Callable[[str, str], Awaitable[None]]] = None):
        self.case = case
        self._emit = emit
        self.lock = lock
        self.dial = dial
        self.on_switch = on_switch
        self.sms = sms
        self.call_back = call_back
        self.state = "GREET"
        self.ended = False
        self.person_gone = False
        self.tries: dict[str, int] = {}
        self.last_question: Optional[tuple[str, dict]] = None
        self.entry: Optional[dict] = None
        self.office_call = None
        self.slow = False
        # set by the session on phone calls (see app/bridge.py); defaults: nothing can be joined
        self.can_transfer: Callable[[], bool] = lambda: False
        self.transfer: Optional[Callable[[str], Awaitable[bool]]] = None
        self.can_join: Callable[[], bool] = lambda: False
        self.join_office: Optional[Callable[[Any], Awaitable[bool]]] = None

    # ---------- plumbing ----------

    @property
    def lang(self) -> str:
        return self.case.language

    def expecting_for_nlu(self) -> Optional[str]:
        return {"R_FACT": "fact", "R_NAME": "name", "W_NAME": "name", "T_NAME": "name", "W_EMPLOYER": "employer",
                "W_PHONE": "employer_phone", "T_FAMILY": "family", "T_NUMBER": "family", "K_FAMILY": "family", "T_SAFETY": "ongoing",
                "CONSENT": "consent", "RETRY_CONSENT": "consent", "F_NAME": "name"}.get(self.state)

    async def emit(self, kind: str, payload: dict) -> None:
        await self._emit(kind, payload)

    async def set_state(self, state: str) -> None:
        self.state = state
        await self.emit("state", {"state": state})

    async def decide(self, text: str) -> None:
        await self.emit("decision", {"text": text})

    async def say(self, key: str, ask: bool = False, **kw) -> None:
        gloss_kw = {k: (v.get("en") if isinstance(v, dict) else v) for k, v in kw.items()}
        kw_local = {k: (L.pick(v, self.lang) if isinstance(v, dict) else v) for k, v in kw.items()}
        text = L.line(key, self.lang, **kw_local)
        gloss = L.line(key, "en", **gloss_kw) if self.lang != "en" else None
        if ask:
            self.last_question = (key, kw)
        await self.emit("say", {"who": "roko", "key": key, "text": text, "speech": text, "gloss": gloss,
                                "lang": self.lang, "slow": self.slow})

    async def push_case(self) -> None:
        C.save(self.case)
        await self.emit("case", {"case": self.case.public(), "token": access.token("case", self.case.id)})

    def _try(self, key: str) -> int:
        self.tries[key] = self.tries.get(key, 0) + 1
        return self.tries[key]

    # ---------- entry points ----------

    async def start(self) -> None:
        if self.case.details.get("missed_call"):
            # A ring-back after a missed call: first make sure this person really gave it.
            await self.set_state("MISSED")
            await self.say("P_MISSED_ASK", ask=True)
            await self.push_case()
            return
        await self.set_state("GREET")
        await self.say("P_GREET", ask=True)
        await self.set_state("STORY")
        await self.push_case()

    async def _in_missed(self, text: str, said: Said) -> None:
        # Only a clear "no" ends it: nothing is dialled later without a yes to a plan, so "haan ji", "yes, who's
        # this?" or a misheard reply may go on to the greeting.
        if said.yes_no == "no" and not said.situation:
            self.case.log("Ring-back after a missed call: they said they didn't call; ended")
            await self.say("P_MISSED_BYE")
            await self.end("not_confirmed")
            return
        self.case.log("Ring-back after a missed call: confirmed")
        if said.situation:                       # they went straight into their story
            self.state = "STORY"
            await self._in_story(text, said)
            return
        await self.say("P_GREET", ask=True)
        await self.set_state("STORY")

    async def on_said(self, text: str, said: Said) -> None:
        if self.ended:
            return
        # Names, numbers and company names ("Sharma Construction") say nothing about the language.
        free_talk = self.expecting_for_nlu() not in ("name", "employer", "employer_phone", "family", "fact")
        # During the office call the person's line may carry echo (the bank call on a laptop speaker
        # next to the phone): nothing heard then may change the language.
        echo_risk = self.state == "CALLING"
        if (said.language in L.LANGS and free_talk and not echo_risk and len(text.split()) >= 3
                and said.language != self.case.language and not self.case.details.get("lang_locked")):
            self.case.language = said.language
            await self.emit("language", {"language": said.language})
        if not said.sensitive and not echo_risk:
            from .langask import asked_language
            want = asked_language(text)
            if want and want in L.LANGS:
                self.case.language = want
                self.case.details["lang_locked"] = True     # asked for: keep it until asked again
                await self.emit("language", {"language": want})
                await self.decide(f"Person asked to talk in {want}")
                await self.say("P_LANG_OK")
                await self.repeat_question()
                return
        if said.sensitive:
            await self.emit("flag", {"kind": "sensitive", "what": said.sensitive})
            await self.decide(f"{said.sensitive.upper()} read out: stopped, removed from the transcript, never sent to a model")
            await self.say("P_STOP_SENSITIVE")
            await self.repeat_question()
            return
        # "officer se baat karao": a person, not a mention of one ("CBI officer video call pe hai").
        # Names and numbers are never read as a request.
        if (self.expecting_for_nlu() not in ("name", "employer") and self.state != "CALLING"
                and rules.asks_for_human(text.lower())):
            await self.handoff("caller_asked_for_person")
            return
        if (self.state != "CALLING" and is_meta(text) and not (said.office_id or said.kind)
                and said.situation in (None, "is_this_real")):
            await self.say("P_ABOUT")
            await self.repeat_question()
            return
        handler = getattr(self, f"_in_{self.state.lower()}", None)
        if handler:
            await handler(text, said)

    async def repeat_question(self) -> None:
        if self.last_question:
            key, kw = self.last_question
            await self.say(key, ask=True, **kw)

    async def on_silence(self, seconds: int) -> None:
        if self.ended:
            return
        if self.state == "CALLING":
            if seconds >= 15:
                await self.say("P_WAITING")
            return
        if seconds >= 30:
            await self._say_t("SILENCE_END")
            await self.end("silence")
        elif seconds >= 15:
            await self._say_t("SILENCE_2")
        elif seconds >= 5:
            await self._say_t("SILENCE_1")

    async def _say_t(self, key: str) -> None:
        text = T.line(key, self.lang)
        await self.emit("say", {"who": "roko", "key": key, "text": text, "speech": text,
                                "gloss": T.gloss(key) if self.lang != "en" else None, "lang": self.lang, "slow": self.slow})

    async def time_up(self) -> None:
        if self.ended:
            return
        await self._say_t("TIME_UP")
        await self.end("time_limit")

    async def end(self, reason: str) -> None:
        if self.ended:
            return
        self.ended = True
        await self.push_case()
        await self.emit("call_ended", {"reason": reason})

    async def person_left(self) -> None:
        """The person hung up. A call in progress still finishes; the answer comes by call-back."""
        self.person_gone = True

    def summary(self) -> str:
        """What a person taking over hears first (English)."""
        c, d = self.case, self.case.details
        parts = [f"{(c.situation or 'new').replace('_', ' ')} case"]
        if d.get("first_name"):
            parts.append(f"for {d['first_name']}")
        if c.plan:
            parts.append(f"about {c.plan.office_name}")
        if c.verdict:
            parts.append(f"; the answer so far: {c.verdict.get('answer')}")
        story = d.get("story")
        return " ".join(parts) + (f". They said: {story[:220]}" if story else ".")

    async def handoff(self, reason: str) -> None:
        """A person instead of Roko. 'Connecting you' only when a phone will really ring."""
        if self.ended:
            return
        live = self.can_transfer()
        self.case.log("Caller asked for a person" if reason == "caller_asked_for_person" else f"Hand-over ({reason.replace('_', ' ')})")
        await self.emit("flag", {"kind": "handoff", "reason": reason})
        await self.say("P_HANDOFF" if live else "P_HANDOFF_SAVED")
        if live and self.transfer and await self.transfer(self.summary()):
            await self.decide("Put through to a person; their phone heard the summary first")
            self.case.log("Put through to a person")
        else:
            await self.decide("Saved for a person to follow up")
            if live:
                await self.say("P_HANDOFF_SAVED")
        await self.end("handoff")

    # ---------- the story ----------

    async def _in_story(self, text: str, said: Said) -> None:
        self.case.details["story"] = (self.case.details.get("story", "") + " " + text).strip()[:1000]
        sit = said.situation
        if not sit and pay_first(text):
            sit = "is_this_real"
        if sit in (None, "threatened", "money_gone") and family_scam(text):
            sit = "is_this_real"        # "Mummy, accident ho gaya, paise bhejo": a message to check, then ask the real person
        if not sit:
            if said.office_id or said.kind:
                sit = "is_this_real"
            else:
                # Open-ended: what Roko does, then examples, then once more; only then a polite goodbye.
                n = self._try("story")
                if n <= 3:
                    await self.say(("P_WHAT", "P_EXAMPLES", "P_UNCLEAR")[n - 1], ask=True)
                    return
                await self.say("P_STORY_BYE")
                await self.end("unclear")
                return
        self.case.situation = sit
        if sit == "is_this_real" and said.phone:
            self.case.details["message_number"] = said.phone
        self.case.log(f"Situation: {sit.replace('_', ' ')}")
        await self.emit("situation", {"situation": sit})
        await self.decide(f"Situation: {sit.replace('_', ' ')}")
        await self.push_case()
        if sit == "money_gone":
            if settings.money_gone_flow == "practice":
                self.case.details["story"] = text[:300]
                await self.say("P_MONEY_GONE")
                await self.to_practice()
                return
            await self.start_fraud(text, said)
            return
        if sit == "threatened":
            await self.start_threat(text, said)
            return
        if sit == "owe_me":
            await self.start_wages(text, said)
            return
        entry = directory.get(said.office_id) if said.office_id else None
        if not (entry and entry.get("known_answer")):        # a sourced known answer says it better
            if await self.check_message(self.case.details["story"], said):
                return
        await self.start_verify(said)

    async def check_message(self, text: str, said: Said) -> bool:
        """Run the message through India's rules (check/). True if that settled it (a scam)."""
        from ..check import check as run_checks
        from ..check.rules import extract
        has_link = bool(extract(text).links)
        if has_link:
            await self.say("P_CHECK_INTRO")
        try:
            report = await run_checks(text, live_checks=has_link, visitor=self.who(), source="voice")
        except Exception:
            log.exception("message check failed")
            return False
        pub = report.public()
        self.case.details["check"] = pub
        await self.emit("check", {"report": pub})
        await self.decide(f"Checked the message against {len(report.checks)} rules: {report.verdict} "
                          f"({pub['red']} red, {pub['amber']} amber)")
        if report.verdict == "scam":
            reds = [c for c in report.checks if c.status == "fail" and f"C_{c.id}" in L.LINES][:2]
            reasons = " ".join(L.line(f"C_{c.id}", self.lang, **{k: str(v) for k, v in c.data.items()}) for c in reds)
            self.case.verdict = {"answer": "no", "known": True, "office": "Roko's checks", "source": None,
                                 "rules": [c.id for c in report.checks if c.status == "fail"]}
            self.case.status = "answered"
            self.case.log("Scam by rule: " + "; ".join(c.detail for c in report.checks if c.status == "fail"))
            await self.say("P_CHECK_SCAM", reasons=reasons or L.line("P_SCAM_NEXT", self.lang))
            await self.tell_family(report, reds)
            if any(c.id in ("family_emergency", "new_number") and c.status == "fail" for c in report.checks):
                await self.offer_family_check(report)
                return True
            if any(c.id == "call_mobile" for c in reds):
                self.case.details["number_said"] = True
            entry = self._entry_for(report, said)
            if entry and directory.dialable(entry):
                # The rules are sure; the office itself is proof. The plan still asks before any call.
                said.office_id = entry["id"]
                await self.say("P_CHECK_CONFIRM", office=entry["name"])
                await self.push_case()
                return False
            await self.say("P_SCAM_NEXT")
            await self.push_case()
            await self.after()
            return True
        if report.verdict in ("suspicious", "no_red_flags"):
            await self.say("P_CHECK_SUSPICIOUS" if report.verdict == "suspicious" else "P_CHECK_CLEAN")
            entry = self._entry_for(report, said)
            if entry:
                said.office_id = entry["id"]
            else:
                await self.say("P_CHECK_SAFE_HABITS")
        return False

    def who(self) -> str:
        """Whose check this is: the browser that started it, else the phone that's talking."""
        v = getattr(self, "visitor", None)
        return "v:" + v[:64] if v else "p:" + (self.case.msisdn or self.case.id)

    async def tell_family(self, report, reds) -> None:
        from ..check import family
        reason = L.line(f"C_{reds[0].id}", self.lang, **{k: str(v) for k, v in reds[0].data.items()}) if reds else ""
        fam = await family.maybe_alert(self.who(), report, reason)
        if fam and fam["status"] == "calling":
            rel = fam["relation"]
            word = L.relation_word(rel, self.lang) if rel in L.RELATIONS else L.pick(
                {"hi": "परिवार", "en": "family", "mr": "कुटुंब", "kn": L.word("family_member", "kn"), "te": L.word("family_member", "te")}, self.lang)
            await self.decide(f"Family alert: ringing the saved {rel}")
            self.case.log(f"Told the saved {rel} about the scam")
            await self.say("P_FAMILY_TOLD", relation=word)

    def _entry_for(self, report, said: Said) -> Optional[dict]:
        """The directory entry for whoever the message claims to be from."""
        if said.office_id:
            return directory.get(said.office_id)
        from ..check.rules import BRANDS
        dir_id = BRANDS[report.brand].get("dir") if report.brand else None
        return directory.get(dir_id) if dir_id else None

    async def _in_after(self, text: str, said: Said) -> None:
        if said.situation or pay_first(text):
            self.state = "STORY"
            self.tries.pop("story", None)
            await self._in_story(text, said)
            return
        done = said.yes_no == "no" or _has(norm(text), DONE_WORDS) or said.unknown
        if not done and self._try("after") == 1 and len(text.split()) >= 2:
            # Not a goodbye and not a new case: say once what Roko can still do.
            await self.say("P_AFTER_HELP", ask=True)
            return
        await self.say("P_GOODBYE")
        await self.end("done")

    # ---------- is this real? ----------

    async def start_verify(self, said: Said) -> None:
        if said.office_id:
            await self.use_entry(directory.get(said.office_id))
            return
        self.case.details["kind"] = said.kind
        await self.say("P_ASK_SENDER", ask=True)
        await self.set_state("R_SENDER")

    async def _in_r_sender(self, text: str, said: Said) -> None:
        if said.office_id:
            await self.use_entry(directory.get(said.office_id))
            return
        if not said.unknown:
            self.case.details["sender_said"] = text[:120]
            words = text.split()
            named = (1 <= len(words) <= 6 and not said.yes_no and not text.strip().endswith("?")
                     and re.search(r"[A-Za-zऀ-ॿఀ-౿ಀ-೿]{3,}", text))
            if named:
                # A name Roko can't find in the checked list: never called, queued for checking.
                self.tries["sender"] = 2
        if self._try("sender") < 2 and not said.unknown:
            await self.say("P_UNCLEAR", ask=True)
            return
        await self.decide("Organisation not in the checked directory: Roko will not call anyone")
        if self.case.details.get("sender_said"):
            name = C.add_wanted(self.case.details["sender_said"], self.case.details.get("kind"))
            if name:
                self.case.log(f"Not in the checked list: '{name}' added to the list to check")
        await self.say("P_NOT_LISTED")
        await self.say("P_SCAM_NEXT")
        await self.after()

    async def use_entry(self, entry: Optional[dict]) -> None:
        if not entry:
            await self.say("P_NOT_LISTED")
            await self.after()
            return
        self.entry = entry
        self.case.details["office_id"] = entry["id"]
        await self.decide(f"Directory: {entry['name']} ({entry['status']}, checked {entry.get('checked')}, source {site_of(entry.get('source'))})")
        await self.flag_message_number(entry)
        known = entry.get("known_answer")
        if known:
            self.case.verdict = {"answer": "no", "known": True, "office": entry["name"], "source": known.get("source")}
            self.case.status = "answered"
            self.case.log(f"Known answer from {site_of(known.get('source'))}: {known['en']}")
            await self.say("P_KNOWN_SCAM", answer=L.known_answer(entry["id"], known))
            await self.say("P_SCAM_NEXT")
            await self.push_case()
            await self.after()
            return
        if not directory.dialable(entry):
            await self.decide(f"{entry['name']}: number {entry['status']}, not dialled")
            await self.say("P_UNVERIFIED", office=entry["name"])
            await self.say("P_SCAM_NEXT")
            await self.after()
            return
        fact = entry.get("account_fact")
        if fact:
            await self.say("P_ASK_FACT", ask=True, office=entry["name"],
                           label={lng: L.label(fact["key"], lng) for lng in L.LANGS})
            await self.set_state("R_FACT")
            return
        await self.ask_name("R_NAME")

    async def flag_message_number(self, entry: dict) -> None:
        """The number a scam message asks you to call is never the office's own."""
        num = self.case.details.get("message_number")
        if not num:
            return
        official = {"".join(ch for ch in n["dial"] if ch.isdigit())[-10:] for n in entry.get("numbers", [])}
        if num[-10:] in official:
            self.case.details["message_number_official"] = True
            return
        self.case.details["message_number_official"] = False
        self.case.log(f"Number in the message ({num[:2]}••••••{num[-2:]}) is not in {entry['name']}'s official list")
        await self.emit("flag", {"kind": "scam_number", "number": num, "office": entry["name"]})
        await self.decide(f"Number in the message is not {entry['name']}'s: do not call it")
        if not self.case.details.get("number_said"):     # the message check may have said it already
            await self.say("P_FLAG_NUMBER", number=spoken_phone(num), office=entry["name"])
        await self.push_case()

    async def _in_r_fact(self, text: str, said: Said) -> None:
        fact = (self.entry or {}).get("account_fact") or {}
        d = said.digits or ""
        if said.unknown or not d:
            if not said.unknown and self._try("fact") < 2:
                await self.say("P_UNCLEAR", ask=True)
                return
            self.case.details.pop("fact", None)
        else:
            if fact.get("key") == "account_last4":
                d = d[-4:]
            if len(d) < 4:
                if self._try("fact") < 2:
                    await self.say("P_UNCLEAR", ask=True)
                    return
                d = ""
            if d:
                self.case.details["fact"] = {"key": fact.get("key"), "value": d}
        await self.ask_name("R_NAME")

    async def ask_name(self, state: str) -> None:
        await self.say("P_ASK_NAME", ask=True)
        await self.set_state(state)

    async def _in_r_name(self, text: str, said: Said) -> None:
        if not said.name and self._try("name") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        self.case.details["first_name"] = said.name or ""
        await self.plan_verify()

    async def plan_verify(self) -> None:
        e = self.entry or {}
        fact = self.case.details.get("fact")
        with_fact, general = QKIND_FOR_KIND.get(e.get("kind"), (None, "sender_general"))
        qkind = with_fact if (fact and with_fact) else general
        name = self.case.details.get("first_name") or ""
        num = directory.first_number(e) or {}
        fkey = (fact or {}).get("key") or "consumer_number"
        fval = (fact or {}).get("value") or ""
        q = {lng: L.question(qkind, lng, office=e.get("name", ""), fact=" ".join(fval) if fkey == "account_last4" else fval,
                             label_hi=L.label(fkey, "hi"), label_en=L.label(fkey, "en"), label_mr=L.label(fkey, "mr"),
                             label_kn=L.label(fkey, "kn"), label_te=L.label(fkey, "te"))
             for lng in L.LANGS}
        plan = C.Plan(purpose="verify", qkind=qkind, office_id=e.get("id"), office_name=e.get("name", ""),
                      number_display=num.get("display", ""), dial=num.get("dial"), source=e.get("source"),
                      checked=e.get("checked"), first_name=name, facts={fkey: fval} if fval else {},
                      question_en=q["en"], question_hi=q["hi"], question_local=L.pick(q, self.lang),
                      person_lang=self.lang, menu=bool(e.get("ivr", e.get("kind") in ("bank", "shop", "telecom"))))
        await self.propose(plan, "P_PLAN", office=e.get("name", ""), number=num.get("display", ""),
                           site=site_of(e.get("source")), name=name or {"hi": "आप", "en": "you", "mr": "तुम्ही", "kn": L.word("you", "kn"), "te": L.word("you", "te")},
                           question={lng: q[lng][:1].upper() + q[lng][1:] for lng in q})

    # ---------- shared: approve, call, answer ----------

    async def propose(self, plan: C.Plan, key: str, **kw) -> None:
        self.case.plan = plan
        self.case.status = "awaiting_approval"
        self.case.log(f"Plan: call {plan.office_name} on {plan.number_display} and ask: {plan.question_en}")
        await self.emit("plan", {"plan": {**C.asdict(plan), "dial": None}})
        await self.push_case()
        await self.say(key, ask=True, **kw)
        if not C.calls_live(self.case, office=bool(plan.office_id)) and plan.purpose in ("verify", "fraud"):
            await self.say("P_PLAN_STAGE" if self.case.details.get("demo_office_phone") else "P_PLAN_DEMO")
        await self.set_state("CONSENT")

    async def _in_consent(self, text: str, said: Said) -> None:
        if said.yes_no == "yes":
            await self.call_now()
            return
        if said.yes_no == "no":
            self.case.status = "closed"
            self.case.log("Person said no: nothing dialled")
            await self.push_case()
            await self.say("P_NO_CALL")
            await self.after()
            return
        if self._try("consent") < 3:
            await self.say("P_CONFIRM_CALL", ask=True)
        else:
            await self.say("P_NO_CALL")
            await self.after()

    async def call_now(self) -> None:
        plan = self.case.plan
        assert plan is not None
        plan.approved_at = self.case.now().isoformat(timespec="seconds")
        self.case.log("Person approved the call")
        await self.emit("consent", {"at": plan.approved_at})
        oc, why = await self.dial(self.case, plan, on_event=self.relay, on_done=self.office_done)
        if not oc:
            await self.decide(f"Call not placed: {why}")
            self.case.log(f"Call not placed ({why})")
            await self.push_case()
            await self.say("P_CANT_DIAL", number=plan.number_display)
            await self.after()
            return
        self.office_call = oc
        oc.can_join = lambda: (not self.person_gone and not self.ended and self.can_join()
                               and oc.leg == "phone" and bool(oc.twilio_sid))
        self.case.status = "calling"
        await self.push_case()
        office: Any = plan.office_name
        if plan.purpose == "family":
            rel = self.case.details.get("relation")
            office = {lng: L.relation_word(rel, lng) for lng in L.LANGS} if rel in L.RELATIONS else office
        await self.say("P_CALLING", office=office)
        if plan.purpose == "fraud":
            await self.say("P_FRAUD_1930")      # while the bank's phone menu plays
        await self.set_state("CALLING")

    async def relay(self, kind: str, evt: dict) -> None:
        """Office-side events, shown live on the person's screen (never spoken to them)."""
        if self.ended and self.person_gone:
            return
        payload = {k: v for k, v in evt.items() if k not in ("type", "seq", "t", "audio", "audio_mime", "call_id")}
        try:
            await self.emit("office", {"kind": kind, **payload})
        except Exception:
            pass

    async def office_done(self, oc) -> None:
        async with self.lock:
            await self.on_verdict(oc.verdict or {"answer": "unclear"})

    async def on_verdict(self, v: dict) -> None:
        c = self.case
        c.verdict = v
        c.status = "answered"
        if v.get("reason") == "voicemail":
            c.log(f"Voicemail picked up at {v.get('office')}; Roko left no message and hung up")
        else:
            c.log(f"Answer from {v.get('office')}: {v.get('answer')}" + (f", ref {v['reference']}" if v.get("reference") else ""))
        purpose = (c.plan.purpose if c.plan else "verify")
        keys: list[tuple[str, dict]] = []
        if purpose == "verify":
            keys = self.verify_lines(v)
        elif purpose == "wages":
            keys = self.wage_lines(v)
        elif purpose == "family":
            keys = self.family_lines(v)
        elif purpose == "fraud":
            keys = self.fraud_lines(v)
        await self.push_case()
        if v.get("join") and not (self.ended or self.person_gone):
            if await self.join_now(purpose):
                return
        if self.ended or self.person_gone:
            await self.call_back_with(keys)
            return
        if purpose == "verify" and v.get("answer") == "no_answer" and self.may_retry():
            await self.say("P_RETRY_ASK", ask=True, office=c.plan.office_name if c.plan else "",
                           minutes=self.retry_minutes())
            await self.set_state("RETRY_CONSENT")
            return
        for key, kw in keys:
            await self.say(key, **kw)
        if purpose == "verify":
            await self.sms_verdict(v)
        if purpose == "family" and v.get("answer") != "yes" and not c.details.get("family_check") and self._try("family_round") < 2:
            await self.set_state("T_FAMILY")
            return
        await self.after()

    async def sms_verdict(self, v: dict) -> None:
        c = self.case
        if not (self.sms and c.msisdn and v.get("answer") in ("no", "yes", "need_person")):
            return
        what = {"no": "no unpaid bill, notice or message from them. The message you got is fake; don't pay or call it.",
                "yes": "a bill is unpaid. Pay only in their own app or website, never through the message.",
                "need_person": "they will only speak to the account holder. Call them yourself on " + (c.plan.number_display if c.plan else "their official number") + "."}[v["answer"]]
        ref = f" Ref {v['reference']}." if v.get("reference") else ""
        await self.sms(c.msisdn, f"ROKO (demo): {v.get('office')} says {what}{ref}")

    # ---------- one retry when the office didn't pick up ("Is this real?") ----------
    #
    # Asked, never assumed: Roko offers one more try and calls only on a yes. The retry goes
    # through the same dialer (never-dial list, calls per number per day, the Twilio budget),
    # happens at most once per case, and the answer comes back by call-back (phone) or on the
    # case page (browser), plus the usual SMS summary.

    def may_retry(self) -> bool:
        c = self.case
        return bool(c.plan and c.plan.purpose == "verify" and not c.details.get("retry"))

    def retry_minutes(self) -> int:
        return max(1, round(settings.office_retry_after_s / 60))

    async def _in_retry_consent(self, text: str, said: Said) -> None:
        p = self.case.plan
        office = p.office_name if p else ""
        if said.yes_no == "yes":
            self.schedule_retry()
            await self.push_case()
            await self.say("P_RETRY_SET", office=office, minutes=self.retry_minutes())
            await self.after()
            return
        if said.yes_no == "no" or self._try("retry_consent") >= 2:
            self.case.details["retry"] = {"state": "declined"}
            self.case.log("Person didn't want another try")
            await self.push_case()
            await self.say("P_NO_ANSWER", office=office, number=p.number_display if p else "")
            await self.after()
            return
        await self.repeat_question()

    def schedule_retry(self) -> None:
        c = self.case
        at = c.now() + timedelta(seconds=settings.office_retry_after_s)
        c.details["retry"] = {"state": "scheduled", "at": at.isoformat(timespec="minutes")}
        c.status = "chasing"
        c.log(f"Person agreed: Roko will try {c.plan.office_name if c.plan else 'the office'} once more at {at.strftime('%H:%M')}")
        task = asyncio.create_task(self._retry_later(settings.office_retry_after_s, c.plan))
        RETRY_TASKS.add(task)
        task.add_done_callback(RETRY_TASKS.discard)

    async def _retry_later(self, delay: float, plan: Optional[C.Plan]) -> None:
        try:
            await asyncio.sleep(max(0.0, delay))
            await self.retry_office(plan)
        except asyncio.CancelledError:
            pass
        except Exception as e:      # a failed retry must never take the server down
            log.warning("office retry failed: %s", repr(e)[:200])

    async def retry_office(self, plan: Optional[C.Plan]) -> None:
        c, p = self.case, self.case.plan
        r = c.details.get("retry") or {}
        if r.get("state") != "scheduled" or not p:
            return
        if p is not plan:
            # She moved on to something else on this call: the yes was for the old plan only.
            r["state"] = "cancelled"
            c.log("Retry cancelled: the case moved on to a new plan")
            C.save(c)
            return
        r["state"] = "calling"
        c.log(f"Retry: calling {p.office_name} once more")
        C.save(c)

        async def quiet(kind: str, evt: dict) -> None:
            return None

        oc, why = await self.dial(c, p, on_event=quiet, on_done=self._retry_done)
        if not oc:
            r.update(state="failed", why=why)
            c.status = "answered"
            c.log(f"Retry not placed ({why})")
            await self.deliver([("P_RETRY_FAILED", {"office": p.office_name, "number": p.number_display})])

    async def _retry_done(self, oc) -> None:
        async with self.lock:
            c = self.case
            v = oc.verdict or {"answer": "unclear"}
            c.verdict = v
            c.status = "answered"
            (c.details.get("retry") or {}).update(state="done", answer=v.get("answer"))
            c.log(f"Retry answer from {v.get('office')}: {v.get('answer')}"
                  + (f", ref {v['reference']}" if v.get("reference") else ""))
            await self.deliver([("P_RETRY_INTRO", {"office": c.plan.office_name if c.plan else ""})]
                               + self.verify_lines(v))
            await self.sms_verdict(v)

    async def deliver(self, keys: list[tuple[str, dict]]) -> None:
        """Say it if the person is still on this call; otherwise ring them back with it."""
        if self.ended or self.person_gone:
            await self.call_back_with(keys)
        else:
            for key, kw in keys:
                await self.say(key, **kw)
        await self.push_case()

    async def join_now(self, purpose: str) -> bool:
        """The family member said yes, or the office will only talk to the person: put the two
        calls together and step out. Falls back to the usual answer if joining fails."""
        oc, c = self.office_call, self.case
        if purpose == "family":
            await self.say("K_JOINING" if c.details.get("family_check") else "T_JOINING", relation=self.rel_words())
        elif purpose == "fraud":
            await self.say("P_JOIN_BANK", office=c.plan.office_name if c.plan else "")
        else:
            await self.say("P_JOIN_OFFICE", office=c.plan.office_name if c.plan else "")
        ok = bool(self.join_office and oc and await self.join_office(oc))
        if not ok:
            c.log("Couldn't join the calls")
            if oc and oc.hangup_leg:
                asyncio.create_task(oc.hangup_leg())
            return False
        who = "family member" if purpose == "family" else (c.plan.office_name if c.plan else "office")
        c.log(f"Joined the person and the {who} in one call; Roko stepped out")
        if purpose == "family":
            c.status = "closed"
        await self.emit("bridge", {"with": who, "purpose": purpose})
        await self.decide(f"Joined the person and the {who} in one call; Roko stepped out")
        await self.end("joined")
        return True

    async def call_back_with(self, keys: list[tuple[str, dict]]) -> None:
        texts = [L.line(k, self.lang, **{kk: (L.pick(vv, self.lang) if isinstance(vv, dict) else vv)
                                         for kk, vv in kw.items()}) for k, kw in keys]
        body = " ".join(texts)
        self.case.details["callback"] = {"text": body, "lang": self.lang, "at": self.case.now().isoformat(timespec="minutes")}
        self.case.log("Answer sent by call-back")
        C.save(self.case)
        await self.emit("callback", {"text": body, "lang": self.lang})
        if self.call_back and self.case.msisdn:
            try:
                await self.call_back(self.case.msisdn, body)
            except Exception as e:
                log.warning("call-back failed: %s", e)

    async def after(self) -> None:
        await self.say("P_ANYTHING_ELSE", ask=True)
        await self.set_state("AFTER")

    def verify_lines(self, v: dict) -> list[tuple[str, dict]]:
        p = self.case.plan
        office = p.office_name if p else ""
        a = v.get("answer")
        out: list[tuple[str, dict]] = []
        if a == "no":
            said = L.SAID_NO.get(v.get("qkind") or "", L.SAID_NO["sender_general"])
            out.append(("P_VERDICT_FAKE", {"office": office, "said": said}))
        elif a == "yes":
            amt = v.get("amount_inr")
            due = ({"hi": f"₹{fmt_inr(amt)} का बिल बाकी है।", "en": f"a bill of ₹{fmt_inr(amt)} is unpaid.",
                    "mr": f"₹{fmt_inr(amt)} चं बिल बाकी आहे.",
                    **{lng: L.word("bill_due", lng, amount=fmt_inr(amt)) for lng in L.SOUTH_LANGS}} if amt else
                   {"hi": "एक बिल बाकी है।", "en": "a bill is unpaid.", "mr": "एक बिल बाकी आहे.",
                    **{lng: L.word("a_bill_due", lng) for lng in L.SOUTH_LANGS}})
            out.append(("P_VERDICT_DUE", {"office": office, "due": due}))
        elif a == "need_person":
            out.append(("P_VERDICT_PERSON", {"office": office, "number": p.number_display if p else ""}))
        elif a == "no_answer":
            out.append(("P_NO_ANSWER", {"office": office, "number": p.number_display if p else ""}))
        else:
            out.append(("P_VERDICT_UNCLEAR", {"office": office, "number": p.number_display if p else ""}))
        if v.get("reference"):
            out.append(("P_REFERENCE", {"ref": " ".join(v["reference"])}))
        return out

    # ---------- money owed ----------

    # ---------- money already gone: call the bank's real line and put the person through ----------
    #
    # Roko can't see an account and never asks for a login, OTP or PIN. What it can do is what a
    # calm relative would: find the bank's official number, get through its phone menu, tell the
    # person who answers what happened in one checked sentence, and join the customer into that
    # call. The complaint details for 1930 / cybercrime.gov.in are put on screen; Roko never dials
    # 1930 itself (dialer NEVER). Banks Roko can't dial fall back to the practice flow (simulated,
    # labelled).

    async def start_fraud(self, text: str, said: Said) -> None:
        from ..check.rules import extract
        from ..numbers import parse_time
        d = self.case.details
        d["story"] = d.get("story") or text[:300]
        if said.amount_inr:
            d["amount_inr"] = said.amount_inr
        bank = directory.get(said.office_id) if said.office_id else None
        if bank and bank.get("kind") == "bank":
            d["office_id"] = bank["id"]
        when = parse_time(text, self.case.now())
        if when:
            d["fraud_when"] = when.strftime("%H:%M")
        found = extract(text)
        d["fraud_to"] = {"upi": found.upi[:3], "phones": [p for p in found.phones if p][:3]}
        self.take_debit_alert(text)
        await self.say("P_MONEY_GONE")
        await self.next_fraud_question()

    def take_debit_alert(self, text: str) -> None:
        """If the person read out or pasted the bank's debit SMS, take the facts from it instead of asking."""
        from .. import money
        alert = money.read_debit(text, self.case.now())
        if not alert:
            return
        d = self.case.details
        d["debit"] = alert
        d["amount_inr"] = d.get("amount_inr") or alert["amount_inr"]
        if alert.get("bank_id") and directory.get(alert["bank_id"]) and not d.get("office_id"):
            d["office_id"] = alert["bank_id"]
        if alert.get("when"):
            d["fraud_when"] = alert["when"][11:16]
            d["debit_at"] = alert["when"]
        if alert.get("payee_upi") and alert["payee_upi"] not in d["fraud_to"]["upi"]:
            d["fraud_to"]["upi"] = [alert["payee_upi"]] + d["fraud_to"]["upi"][:2]
        self.case.log("Read the bank's debit alert: " + ", ".join(f"{k}={v}" for k, v in alert.items() if k != "channel"))

    async def next_fraud_question(self) -> None:
        d = self.case.details
        if not d.get("office_id"):
            await self.say("P_FRAUD_ASK_BANK", ask=True)
            await self.set_state("F_BANK")
            return
        entry = directory.get(d["office_id"])
        if not (entry and directory.dialable(entry) and directory.first_number(entry)):
            await self.decide(f"{(entry or {}).get('name', 'That bank')}: no number Roko can dial; practice flow (simulated)")
            await self.to_practice()
            return
        if not d.get("amount_inr"):
            await self.say("P_FRAUD_ASK_AMOUNT", ask=True)
            await self.set_state("F_AMOUNT")
            return
        if not d.get("first_name"):
            await self.ask_name("F_NAME")
            return
        await self.plan_fraud()

    async def to_practice(self) -> None:
        """The older report flow, against a simulated bank (labelled as such on screen)."""
        if self.on_switch:
            await self.on_switch(self.case.details.get("story", ""))
            return
        await self.say("P_NOT_LISTED")
        await self.after()

    async def _in_f_bank(self, text: str, said: Said) -> None:
        bank = directory.get(said.office_id) if said.office_id else None
        if bank and bank.get("kind") == "bank":
            self.case.details["office_id"] = bank["id"]
            if said.amount_inr and not self.case.details.get("amount_inr"):
                self.case.details["amount_inr"] = said.amount_inr
            await self.next_fraud_question()
            return
        if self._try("fraud_bank") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        await self.decide("Bank not recognised: practice flow (simulated)")
        await self.to_practice()

    async def _in_f_amount(self, text: str, said: Said) -> None:
        if said.amount_inr:
            self.case.details["amount_inr"] = said.amount_inr
            await self.next_fraud_question()
            return
        if self._try("fraud_amount") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        await self.decide("Amount not understood: practice flow (simulated)")
        await self.to_practice()

    async def _in_f_name(self, text: str, said: Said) -> None:
        if not said.name and self._try("name") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        self.case.details["first_name"] = said.name or ""
        await self.plan_fraud()

    def fraud_complaint(self) -> str:
        """What to give 1930 or cybercrime.gov.in, from what the person said (shown, never sent)."""
        d, c = self.case.details, self.case
        bank = (directory.get(d.get("office_id")) or {}).get("name", "my bank")
        to = d.get("fraud_to") or {}
        parts = [f"Unauthorised debit of Rs {fmt_inr(d.get('amount_inr') or 0)} from my {bank} account",
                 f"on {c.now().strftime('%d %b %Y')}" + (f" at about {d['fraud_when']}" if d.get("fraud_when") else "")]
        if to.get("upi"):
            parts.append("sent to UPI ID " + ", ".join(to["upi"]))
        if to.get("phones"):
            parts.append("the caller/sender used " + ", ".join(to["phones"]))
        lines = [", ".join(parts[:2])] + [x[:1].upper() + x[1:] for x in parts[2:]]
        return ". ".join(lines) + ". I did not make or approve this payment."

    async def plan_fraud(self) -> None:
        d = self.case.details
        e = directory.get(d["office_id"]) or {}
        num = directory.first_number(e) or {}
        amt = int(d["amount_inr"])
        name = d.get("first_name") or ""
        src = num.get("source") or e.get("source")
        facts: dict = {"amount_inr": amt}
        if d.get("fraud_when"):
            facts["when"] = d["fraud_when"]
        q_en = f"Report a payment of Rs {fmt_inr(amt)} the customer didn't make, then connect them"
        plan = C.Plan(purpose="fraud", qkind="fraud_report", office_id=e.get("id"), office_name=e.get("name", ""),
                      number_display=num.get("display", ""), dial=num.get("dial"), source=src,
                      checked=e.get("checked"), first_name=name, facts=facts, question_en=q_en, question_hi=q_en,
                      question_local=q_en, person_lang=self.lang, menu=True)
        d["complaint"] = self.fraud_complaint()
        self.case.log("Complaint details for 1930 / cybercrime.gov.in: " + d["complaint"])
        await self.emit("complaint", {"text": d["complaint"], "where": ["1930", "https://cybercrime.gov.in"]})
        from .. import money
        from datetime import datetime as _dt
        now = self.case.now()
        try:
            debit_at = _dt.fromisoformat(d["debit_at"]) if d.get("debit_at") else None
        except ValueError:
            debit_at = None
        clock = money.liability(debit_at, now)
        d["liability"] = clock
        d["debit_when_text"] = (debit_at or now).strftime("%d %b %Y") + (f" at about {d['fraud_when']}" if d.get("fraud_when") else "")
        d["dispute_letter"] = money.dispute_letter({**d.get("debit", {}), **d}, e.get("name", "my bank"), name, now)
        d["ombudsman"] = money.ombudsman_draft({**d.get("debit", {}), **d}, e.get("name", "my bank"), name, now.date())
        self.case.log(f"RBI liability clock: {clock['band']}, working days used {clock['working_days_used']}")
        if clock["band"] == "zero":
            by = clock["zero_by"]
            await self.say("P_FRAUD_CLOCK", by=f"{by[8:10]}/{by[5:7]}")
        else:
            await self.say("P_FRAUD_CLOCK_LATE", days=str(clock["working_days_used"]))
        await self.propose(plan, "P_PLAN_FRAUD", office=e.get("name", ""), number=num.get("display", ""),
                           site=site_of(src), amount=fmt_inr(amt))

    def fraud_lines(self, v: dict) -> list[tuple[str, dict]]:
        p = self.case.plan
        office, number = (p.office_name, p.number_display) if p else ("", "")
        if v.get("reason") == "told":       # a person heard the report; the person couldn't be joined
            return [("P_FRAUD_CALL_THEM", {"office": office, "number": number})]
        return [("P_FRAUD_NOT_THROUGH", {"office": office, "number": number})]

    async def start_wages(self, text: str, said: Said) -> None:
        if said.amount_inr:
            self.case.details["amount_inr"] = said.amount_inr
        if said.month:
            self.case.details["month"] = said.month
        if said.phone:
            self.case.details["employer_phone"] = said.phone
        await self.say("W_ASK_EMPLOYER", ask=True)
        await self.set_state("W_EMPLOYER")

    async def _in_w_employer(self, text: str, said: Said) -> None:
        words = [w for w in text.replace(",", " ").split() if w.lower().strip(".") not in
                 {"mera", "मेरा", "malik", "मालिक", "my", "boss", "employer", "is", "hai", "है", "ka", "का", "naam",
                  "नाम", "the", "seth", "सेठ", "company", "कंपनी", "owner", "maza", "माझा", "मालक", "aahe", "आहे"}]
        name = " ".join(words[:3]).strip(" .,।") or ""
        from .langask import english_in_devanagari
        if re.search(r"\b(can|could|you|talk|hello|hi|what|please|speak)\b", name.lower()) or english_in_devanagari(name):
            name = ""                               # "can you talk" is a question, not a company
        if not name and self._try("employer") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        self.case.details["employer"] = name[:40] or "the employer"
        if said.phone:
            self.case.details["employer_phone"] = said.phone
        await self.next_wage_question()

    async def next_wage_question(self) -> None:
        d = self.case.details
        emp = d.get("employer", "")
        if not d.get("employer_phone"):
            await self.say("W_ASK_PHONE", ask=True, employer=emp)
            await self.set_state("W_PHONE")
            return
        if not d.get("amount_inr"):
            await self.say("W_ASK_AMOUNT", ask=True)
            await self.set_state("W_AMOUNT")
            return
        if not d.get("first_name"):
            await self.ask_name("W_NAME")
            return
        await self.plan_wages()

    async def _in_w_phone(self, text: str, said: Said) -> None:
        if not said.phone:
            if self._try("phone") < 2:
                await self.say("P_UNCLEAR", ask=True)
                return
            await self.claim_only()
            return
        self.case.details["employer_phone"] = said.phone
        await self.next_wage_question()

    async def _in_w_amount(self, text: str, said: Said) -> None:
        if said.amount_inr:
            self.case.details["amount_inr"] = said.amount_inr
        if said.month:
            self.case.details["month"] = said.month
        if not said.amount_inr and self._try("amount") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        await self.next_wage_question()

    async def _in_w_name(self, text: str, said: Said) -> None:
        if not said.name and self._try("name") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        self.case.details["first_name"] = said.name or ""
        await self.plan_wages()

    def period(self) -> tuple[dict, str]:
        m = self.case.details.get("month")
        if m and m in L.MONTHS:
            hi, en = L.MONTHS[m]
            i = list(L.MONTHS).index(m) + 1
            return ({"hi": f"{hi} ", "en": f"{hi} ", "mr": f"{hi} ",
                     **{lng: L.word("month_of", lng, m=L.month_name(i, lng)) for lng in L.SOUTH_LANGS}}, f" for {en}")
        if m == "last_month":
            return ({"hi": "पिछले महीने ", "en": "पिछले महीने ", "mr": "मागच्या महिन्या",
                     **{lng: L.word("last_month", lng) for lng in L.SOUTH_LANGS}}, " for last month")
        return {lng: "" for lng in L.LANGS}, ""

    async def plan_wages(self) -> None:
        d = self.case.details
        amount = int(d.get("amount_inr") or 0)
        name = d.get("first_name") or ""
        emp = d.get("employer") or ""
        phone = d.get("employer_phone") or ""
        per, per_en = self.period()
        q = {lng: L.question("wages", lng, name=name or ("the worker" if lng == "en" else L.word("worker", lng) if lng in L.SOUTH_LANGS else "कर्मचारी"),
                             amount=fmt_inr(amount), period=per.get(lng, ""), period_en=per_en) for lng in L.LANGS}
        plan = C.Plan(purpose="wages", qkind="wages", office_id=None, office_name=emp, number_display=masked_phone(phone),
                      dial=phone, source=None, checked=None, first_name=name,
                      facts={"amount_inr": amount, "month": d.get("month") or ""},
                      question_en=q["en"], question_hi=q["hi"], question_local=L.pick(q, self.lang),
                      person_lang=self.lang)
        await self.propose(plan, "W_PLAN", employer=emp, phone=spoken_phone(phone), name=name or {"hi": "आप", "en": "you", "mr": "तुम्ही", "kn": L.word("you", "kn"), "te": L.word("you", "te")},
                           amount=fmt_inr(amount), period=per, period_en=per_en)

    def wage_lines(self, v: dict) -> list[tuple[str, dict]]:
        c = self.case
        emp = c.plan.office_name if c.plan else ""
        a = v.get("answer")
        today = c.now().date()
        if a == "promised" and v.get("promised_date"):
            pd = date.fromisoformat(v["promised_date"])
            nxt = pd + timedelta(days=1)
            c.status, c.ladder_step = "chasing", 1
            c.next_action_at = nxt.isoformat()
            c.log(f"{emp} promised to pay by {pd.isoformat()}; next check {nxt.isoformat()}")
            return [("W_PROMISED", {"employer": emp, "date": {l: fmt_date(pd, l) for l in L.LANGS},
                                    "next": {l: fmt_date(nxt, l) for l in L.LANGS}})]
        if a == "paid":
            c.status, c.next_action_at = "closed", None
            c.log(f"{emp} says the wages were paid")
            return [("W_PAID", {"employer": emp})]
        if a == "refused":
            c.status, c.ladder_step = "chasing", 2
            c.claim_draft = claim_text(c)
            c.next_action_at = None
            c.log("Employer refused: SAMADHAN claim drafted for the worker to file")
            if self.sms and c.msisdn:
                asyncio.create_task(self.sms(c.msisdn, "ROKO (demo): your wage claim is ready. File it free at samadhan.labour.gov.in or a Common Service Centre."))
            return [("W_REFUSED", {"employer": emp})]
        if a == "no_answer":
            nxt = today + timedelta(days=1)
            c.status, c.next_action_at = "chasing", nxt.isoformat()
            return [("W_NO_ANSWER", {"employer": emp})]
        nxt = today + timedelta(days=3)
        c.status, c.next_action_at = "chasing", nxt.isoformat()
        return [("W_UNCLEAR", {"employer": emp, "next": {l: fmt_date(nxt, l) for l in L.LANGS}})]

    async def claim_only(self) -> None:
        self.case.claim_draft = claim_text(self.case)
        self.case.status = "chasing"
        self.case.ladder_step = 2
        await self.push_case()
        await self.say("W_REFUSED", employer=self.case.details.get("employer") or "")
        await self.after()

    # ---------- threats ----------

    async def start_threat(self, text: str, said: Said) -> None:
        da = directory.get("digital_arrest")
        police_words = ("cbi", "सीबीआई", "police", "पुलिस", "arrest", "अरेस्ट", "गिरफ्तार", "ed ", "customs", "कस्टम",
                        "warrant", "वारंट", "वॉरंट", "ಪೊಲೀಸ್", "ಸಿಬಿಐ", "ಅರೆಸ್ಟ್", "ಬಂಧನ", "ಕಸ್ಟಮ್ಸ್",
                        "పోలీస్", "సీబీఐ", "అరెస్ట్", "కస్టమ్స్")
        self.case.details["fake_police"] = any(w in text.lower() for w in police_words)
        if da and self.case.details["fake_police"]:
            known = da["known_answer"]
            await self.say("P_KNOWN_SCAM", answer=L.known_answer("digital_arrest", known))
        if said.relation:
            self.case.details["relation"] = said.relation
        if said.phone:
            self.case.details["family_phone"] = said.phone
        await self.say("T_SAFETY", ask=True)
        await self.set_state("T_SAFETY")

    async def _in_t_safety(self, text: str, said: Said) -> None:
        if said.yes_no == "yes":
            await self.emit("flag", {"kind": "ongoing_contact"})
            await self.say("T_HANG_UP")
        await self.next_family_question()

    async def next_family_question(self) -> None:
        d = self.case.details
        if not d.get("relation") and not d.get("family_phone"):
            await self.say("T_ASK_FAMILY", ask=True)
            await self.set_state("T_FAMILY")
            return
        if not d.get("family_phone"):
            await self.say("T_ASK_NUMBER", ask=True)
            await self.set_state("T_NUMBER")
            return
        if not d.get("first_name"):
            await self.ask_name("T_NAME")
            return
        await self.plan_family()

    async def _in_t_family(self, text: str, said: Said) -> None:
        if said.yes_no == "no" and not said.phone and not said.relation:
            await self.say("T_ON_YOUR_OWN")
            await self.after()
            return
        if said.relation:
            self.case.details["relation"] = said.relation
        if said.phone:
            self.case.details["family_phone"] = said.phone
        if not said.relation and not said.phone and self._try("family") >= 2:
            await self.say("T_ON_YOUR_OWN")
            await self.after()
            return
        if not said.relation and not said.phone:
            await self.say("P_UNCLEAR", ask=True)
            return
        await self.next_family_question()

    async def _in_t_number(self, text: str, said: Said) -> None:
        await self._in_t_family(text, said)

    async def _in_t_name(self, text: str, said: Said) -> None:
        if not said.name and self._try("name") < 2:
            await self.say("P_UNCLEAR", ask=True)
            return
        self.case.details["first_name"] = said.name or ""
        await self.plan_family()

    # ---------- ask the real person ("Mummy, accident ho gaya, paise bhejo") ----------
    #
    # The message claims to be family in trouble. Roko offers to call that person on the number
    # the person already has (never a number from the message) and ask one yes/no question:
    # did you send a message asking for money? The usual plan, yes, dialer and guard apply.

    async def offer_family_check(self, report) -> None:
        d = self.case.details
        d["family_check"] = True
        d.pop("relation", None)
        d.pop("family_phone", None)
        d["message_numbers"] = sorted({re.sub(r"\D", "", p)[-10:] for p in report.found.phones} |
                                      ({d["message_number"][-10:]} if d.get("message_number") else set()))
        self.case.log("Family-in-trouble message: offered to call the real person on their own number")
        await self.decide("Family-in-trouble scam pattern: offer to ask the real person, never on the message's number")
        await self.say("K_OFFER", ask=True)
        await self.set_state("K_FAMILY")

    async def _in_k_family(self, text: str, said: Said) -> None:
        d = self.case.details
        if said.yes_no == "no" and not said.phone and not said.relation:
            await self.say("K_DECLINED")
            await self.after()
            return
        if said.relation:
            d["relation"] = said.relation
        if said.phone and said.phone[-10:] in d.get("message_numbers", []):
            await self.decide("Refused: that number came from the scam message")
            await self.say("K_NOT_THAT_NUMBER", ask=True)
            return
        if said.phone:
            d["family_phone"] = said.phone
        if not said.relation and not said.phone and said.yes_no != "yes":
            if self._try("family_check") >= 3:
                await self.say("K_DECLINED")
                await self.after()
                return
            await self.say("P_UNCLEAR", ask=True)
            return
        if not d.get("relation"):
            await self.say("K_ASK_WHO", ask=True)
            return
        if not d.get("family_phone"):
            await self.say("K_ASK_NUMBER", ask=True, relation=self.rel_words())
            return
        if not d.get("first_name"):
            await self.ask_name("T_NAME")
            return
        await self.plan_family()

    def rel_words(self) -> dict:
        rel = self.case.details.get("relation") or "family"
        return {lng: (L.relation_word(rel, lng) if rel in L.RELATIONS else L.pick({"hi": "परिवार के सदस्य", "en": "family member", "mr": "कुटुंबातील व्यक्ती",
                                                   "kn": L.word("family_member", "kn"), "te": L.word("family_member", "te")}, lng))
                for lng in L.LANGS}

    async def plan_family(self) -> None:
        if self.case.details.get("family_check"):
            await self.plan_family_check()
            return
        d = self.case.details
        rel = d.get("relation") or "family"
        phone = d.get("family_phone") or ""
        name = d.get("first_name") or ""
        police = bool(d.get("fake_police"))
        q = {lng: L.question("family", lng, name=name or ("someone in your family" if lng == "en" else L.word("someone_in_family", lng) if lng in L.SOUTH_LANGS else "आपके परिवार के सदस्य"),
                             who_hi="पुलिस बनकर " if police else "", who_en="from someone pretending to be police " if police else "",
                             who_mr="पोलीस असल्याचं भासवून " if police else "",
                             who_kn=L.word("fake_police", "kn") if police else "", who_te=L.word("fake_police", "te") if police else "")
             for lng in L.LANGS}
        rel_words = {lng: (L.relation_word(rel, lng) if rel in L.RELATIONS else L.pick({"hi": "परिवार के सदस्य", "en": "family member", "mr": "कुटुंबातील व्यक्ती",
                                                       "kn": L.word("family_member", "kn"), "te": L.word("family_member", "te")}, lng))
                     for lng in L.LANGS}
        plan = C.Plan(purpose="family", qkind="family", office_id=None, office_name=rel_words["en"],
                      number_display=masked_phone(phone), dial=phone, first_name=name, facts={},
                      question_en=q["en"], question_hi=q["hi"], question_local=L.pick(q, self.lang),
                      person_lang=self.lang)
        await self.propose(plan, "T_PLAN", relation=rel_words, phone=spoken_phone(phone))

    async def plan_family_check(self) -> None:
        d = self.case.details
        phone = d.get("family_phone") or ""
        name = d.get("first_name") or ""
        who = name or "someone in your family"
        q = {lng: L.question("family_check", lng, name=name or ("someone in your family" if lng == "en" else
                             L.word("someone_in_family", lng) if lng in L.SOUTH_LANGS else "आपके परिवार के सदस्य"))
             for lng in L.LANGS}
        words = self.rel_words()
        plan = C.Plan(purpose="family", qkind="family_check", office_id=None, office_name=words["en"],
                      number_display=masked_phone(phone), dial=phone, first_name=name or who, facts={},
                      question_en=q["en"], question_hi=q["hi"], question_local=L.pick(q, self.lang),
                      person_lang=self.lang)
        await self.propose(plan, "K_PLAN", relation=words, phone=spoken_phone(phone))

    def family_lines(self, v: dict) -> list[tuple[str, dict]]:
        if self.case.details.get("family_check"):
            words = self.rel_words()
            ans = v.get("answer")
            if ans == "no":
                self.case.status = "closed"
                self.case.log("The real person says they sent no such message: it was a scam")
                return [("K_SAFE", {"relation": words})]
            if ans == "yes":
                self.case.log("The real person says they did send it")
                return [("K_SENT", {"relation": words})]
            return [("K_UNSURE", {"relation": words})]
        rel = self.case.details.get("relation") or "family"
        words = {lng: (L.relation_word(rel, lng) if rel in L.RELATIONS else L.pick({"hi": "परिवार के सदस्य", "en": "family member", "mr": "कुटुंबातील व्यक्ती",
                                                       "kn": L.word("family_member", "kn"), "te": L.word("family_member", "te")}, lng))
                 for lng in L.LANGS}
        if v.get("answer") == "yes":
            self.case.status = "closed"
            return [("T_COMING", {"relation": words})]
        self.case.details.pop("family_phone", None)
        self.case.details.pop("relation", None)
        return [("T_NOT_REACHED", {"relation": words})]


def claim_text(c: C.Case) -> str:
    d = c.details
    m = d.get("month")
    per = "last month" if m == "last_month" else (m.capitalize() if m else "the period worked")
    tries = [f'{t["at"][:10]}: {t["text"]}' for t in c.timeline if t["text"].startswith("Answer from")]
    lines = [
        "Claim for unpaid wages (Code on Wages, 2019)",
        f"Worker: {d.get('first_name') or '[name]'}",
        f"Employer: {d.get('employer') or '[employer]'}, phone {d.get('employer_phone') or '[phone]'}",
        f"Amount due: Rs {fmt_inr(int(d.get('amount_inr') or 0))} for {per}",
        "Due date: monthly wages are due within seven days of the next month (Code on Wages, 2019; PIB factsheet 23 Nov 2025).",
        "Attempts to resolve: " + ("; ".join(tries) if tries else "phone calls by Roko, an AI assistant, on the worker's behalf."),
        "Request: direct the employer to pay the wages due.",
        "File free on samadhan.labour.gov.in, the UMANG app, or at a Common Service Centre. Filing needs an OTP on the worker's own phone.",
    ]
    return "\n".join(lines)

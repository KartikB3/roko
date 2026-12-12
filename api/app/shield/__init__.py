"""Shield: Roko joins a live suspicious call and speaks up when the caller follows a scam script.

Two ways in, one flow:
- Phone: the person taps "listen in", Roko rings them, and they merge Roko's call into the
  suspicious one (conference calling on their own phone). Roko hears both sides mixed.
- Browser: the suspicious call is on speaker next to a laptop or phone; Roko listens through
  the page's microphone and speaks through its speaker. Nothing on the phone network to fail.

Roko says who it is when it joins. Each sentence it hears goes through code (detect.py); a
red cue gets one plain warning to everyone on the call and, the first time, "please hang up".
Someone starting to read out an OTP or PIN gets an immediate "Stop!". Nothing is recorded but
the cue sentences (secrets redacted), which make the evidence for a complaint afterwards.
"""
from __future__ import annotations

import time
from collections import deque
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Awaitable, Callable, Optional

from ..check.rules import Check
from ..help import lines as L
from .detect import cues
from .lines import SHIELD_LINES

L.LINES.update(SHIELD_LINES)

Emit = Callable[[str, dict], Awaitable[None]]
WARN_KEY = {"digital_arrest": "C_digital_arrest", "remote_app": "C_remote_app", "courier_drugs": "C_courier_drugs",
            "upi_pin_receive": "C_upi_pin_receive"}


class ShieldFlow:
    kind = "shield"
    max_seconds = 900          # a live call can run long; the phone leg has its own Twilio limit

    def __init__(self, emit: Emit, lang: str, name: str = "", who: str = "", now: Callable[[], datetime] = datetime.now):
        self.emit, self.lang, self.name, self.who, self.now = emit, lang, (name or "").strip()[:30], who, now
        self.ended = False
        self.last_question = None
        self.window: deque[str] = deque(maxlen=4)
        self.seen: set[str] = set()
        self.red: list[dict] = []
        self.amber: list[dict] = []
        self.told_hangup = False
        self.last_stop = 0.0
        self.started = time.monotonic()
        self.heard = 0

    # ---------- the interface CallSession uses ----------

    def expecting_for_nlu(self) -> None:
        return None

    async def say(self, key: str, **kw) -> None:
        text = L.line(key, self.lang, **kw)
        await self.emit("say", {"who": "roko", "key": key, "text": text, "speech": text,
                                "gloss": L.line(key, "en", **kw) if self.lang != "en" else None, "lang": self.lang, "slow": False})

    async def start(self) -> None:
        await self.emit("shield", {"state": "listening", "lang": self.lang})
        if self.name:
            await self.say("SHIELD_JOIN_NAMED", name=self.name)
        else:
            await self.say("SHIELD_JOIN")

    async def on_silence(self, level: int) -> None:
        return None            # silence on a call Roko is only listening to is normal

    async def time_up(self) -> None:
        await self.end("time_up")

    # ---------- listening ----------

    async def on_heard(self, text: str, sensitive: Optional[str] = None) -> None:
        if self.ended or not (text or "").strip():
            return
        self.heard += 1
        at = self.now().isoformat(timespec="seconds")
        if sensitive:
            # Someone is reading out a code: stop them first, think later.
            if time.monotonic() - self.last_stop > 10:
                self.last_stop = time.monotonic()
                self.red.append({"cue": "secret_spoken", "detail": f"Someone began saying a {sensitive.upper()} on the call.",
                                 "said": "[redacted]", "at": at})
                await self.emit("shield_cue", {"cue": "secret_spoken", "red": True, "detail": self.red[-1]["detail"]})
                await self.say("SHIELD_STOP_SECRET")
            return
        self.window.append(text)
        found = cues(" ".join(self.window), text)
        fresh = [c for c in found if c.id not in self.seen]
        for c in fresh:
            self.seen.add(c.id)
            item = {"cue": c.id, "detail": c.detail, "said": text[:200], "at": at}
            (self.red if c.red else self.amber).append(item)
            await self.emit("shield_cue", {"cue": c.id, "red": c.red, "detail": c.detail, "said": text[:200]})
        reds = [c for c in fresh if c.red]
        if reds:
            c = reds[0]                     # one warning per sentence: a call isn't a lecture
            await self.say(f"SHIELD_W_{c.id}" if f"SHIELD_W_{c.id}" in L.LINES else WARN_KEY.get(c.id, "SHIELD_HANGUP"))
            if not self.told_hangup:
                self.told_hangup = True
                if self.name:
                    await self.say("SHIELD_HANGUP_NAMED", name=self.name)
                else:
                    await self.say("SHIELD_HANGUP")

    # ---------- after ----------

    def complaint_text(self) -> str:
        """Plain English, ready to paste into cybercrime.gov.in or read out on 1930."""
        when = self.now().strftime("%d %b %Y, %I:%M %p")
        lines = [f"On {when} I received a phone call that followed a known scam pattern. Roko, an AI assistant, "
                 f"was on the call and noted what was said:"]
        for r in self.red:
            lines.append(f"- {r['detail']}" + (f" (\"{r['said']}\")" if r.get("said") and r["said"] != "[redacted]" else ""))
        lines.append("Caller's number: ____ (add it from your phone's call log). Money lost: ____ (if any).")
        return "\n".join(lines)

    async def end(self, reason: str = "ended") -> None:
        if self.ended:
            return
        self.ended = True
        verdict = "scam" if self.red else ("suspicious" if self.amber else "nothing_found")
        summary = {"reason": reason, "verdict": verdict, "red": self.red, "amber": self.amber, "sentences_heard": self.heard,
                   "minutes": round((time.monotonic() - self.started) / 60, 1),
                   "complaint_text": self.complaint_text() if self.red else None,
                   "where_to_report": ["Call 1930", "https://cybercrime.gov.in", "Sanchar Saathi Chakshu (for the caller's number)"]
                   if self.red else []}
        if self.red and self.who:
            try:
                from ..check import family
                report = SimpleNamespace(verdict="scam", brand=None,
                                         checks=[Check(r["cue"], "call", "fail", r["detail"]) for r in self.red])
                reason_line = L.line(f"SHIELD_W_{self.red[0]['cue']}", self.lang) if f"SHIELD_W_{self.red[0]['cue']}" in L.LINES else ""
                summary["family_alert"] = await family.maybe_alert(self.who, report, reason_line, key="FAMILY_ALERT_CALL")
            except Exception:
                summary["family_alert"] = None
        await self.emit("shield_end", summary)

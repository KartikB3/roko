"""Chasing: what Roko does when a promised date passes.

For money owed, the ladder is: ask the employer → if a promised date passes, ask again →
if they refuse or a second promise passes, draft the free SAMADHAN claim for the worker to
file. The person is told by SMS (simulated) and on their case page. A real deployment runs
this from a daily scheduler; the demo moves the case clock forward with "7 days later".
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta
from typing import Optional

from ..bus import bus
from ..validators import fmt_inr
from . import cases as C
from . import lines as L
from .flow import claim_text, fmt_date

log = logging.getLogger("roko.followup")
_gov = None


def init(gov) -> None:
    global _gov
    _gov = gov


async def notify(c: C.Case, text: str) -> None:
    c.details["callback"] = {"text": text, "lang": c.language, "at": c.now().isoformat(timespec="minutes")}
    c.log("Person told: " + text[:120])
    C.save(c)
    bus.publish({"type": "case", "call_id": c.call_id or c.id, "case": c.public()})
    if _gov and c.msisdn:
        try:
            await _gov.send_sms(c.msisdn, "ROKO (demo): " + text)
        except Exception:
            pass


def due(c: C.Case) -> bool:
    if not c.next_action_at or c.status != "chasing":
        return False
    return c.now().date() >= date.fromisoformat(c.next_action_at)


async def advance(c: C.Case, days: int = 0) -> dict:
    """Move the case clock (demo only) and run whatever has come due. days=0 jumps to the
    next follow-up date."""
    if days <= 0 and c.next_action_at:
        days = max(1, (date.fromisoformat(c.next_action_at) - c.now().date()).days)
    days = max(0, min(int(days), 60))
    c.clock_offset_days += days
    c.log(f"Demo clock moved {days} days forward")
    C.save(c)
    ran = None
    if due(c):
        ran = await run_next(c)
    bus.publish({"type": "case", "call_id": c.call_id or c.id, "case": c.public()})
    return {"ran": ran, "case": c.public()}


MAX_FOLLOWUPS = 2     # calls to the employer after the first one, per case, ever


async def run_next(c: C.Case) -> Optional[str]:
    if not c.plan or c.plan.purpose != "wages":
        return None
    from ..outcall import dialer
    if c.ladder_step >= MAX_FOLLOWUPS + 1:
        c.log("Follow-ups used up: Roko won't call the employer again; the claim is the next step")
        C.save(c)
        return None
    c.log("Follow-up: the promised date has passed; asking the employer again")
    c.ladder_step += 1
    C.save(c)

    async def done(oc) -> None:
        await on_followup_verdict(c, oc.verdict or {"answer": "unclear"})

    async def relay(kind: str, evt: dict) -> None:
        return None

    oc, why = await dialer.place(c, c.plan, on_event=relay, on_done=done)
    if not oc:
        c.claim_draft = claim_text(c)
        await notify(c, line(c, "F_CANT_CALL"))
        return "claim"
    c.status = "chasing"
    C.save(c)
    return oc.id


def line(c: C.Case, key: str, **kw) -> str:
    return FOLLOW[key].get(c.language, FOLLOW[key]["hi"]).format(**kw)


FOLLOW = {
    "F_PROMISED": {
        "hi": "{employer} ने फिर कहा कि {date} तक पैसे दे देंगे। उस दिन के बाद भी न मिले तो समाधान पोर्टल वाली शिकायत तैयार है।",
        "en": "{employer} again said they'll pay by {date}. If it hasn't come after that, your SAMADHAN claim is ready.",
        "mr": "{employer} पुन्हा म्हणाले की {date} पर्यंत पैसे देतील. त्यानंतरही मिळाले नाहीत तर समाधान पोर्टलची तक्रार तयार आहे.",
    },
    "F_CLAIM": {
        "hi": "{employer} ने अब तक ₹{amount} नहीं दिए। आपकी मुफ़्त शिकायत तैयार है: samadhan.labour.gov.in पर या नज़दीकी CSC पर दर्ज कीजिए। मज़मून आपके केस पेज पर है।",
        "en": "{employer} still hasn't paid the ₹{amount}. Your free claim is ready: file it on samadhan.labour.gov.in or at a Common Service Centre. The text is on your case page.",
        "mr": "{employer} यांनी अजून ₹{amount} दिले नाहीत. तुमची मोफत तक्रार तयार आहे: samadhan.labour.gov.in वर किंवा जवळच्या CSC वर नोंदवा. मजकूर तुमच्या केस पेजवर आहे.",
    },
    "F_PAID": {
        "hi": "{employer} ने बताया कि पैसे दे दिए गए हैं। अपने खाते में देख लीजिए; न आए हों तो रोको को फिर कॉल कीजिए।",
        "en": "{employer} says the money has been paid. Please check your account; if it hasn't arrived, call Roko again.",
        "mr": "{employer} म्हणाले की पैसे दिले आहेत. तुमचं खातं तपासा; आले नसतील तर रोकोला पुन्हा फोन करा.",
    },
    "F_CANT_CALL": {
        "hi": "मैं आपके मालिक को फिर से कॉल नहीं कर पाया। आपकी समाधान पोर्टल वाली शिकायत तैयार है।",
        "en": "I couldn't call your employer again. Your SAMADHAN claim is ready.",
        "mr": "मी तुमच्या मालकांना पुन्हा फोन करू शकलो नाही. तुमची समाधान पोर्टलची तक्रार तयार आहे.",
    },
}


async def on_followup_verdict(c: C.Case, v: dict) -> None:
    emp = c.plan.office_name if c.plan else ""
    amount = fmt_inr(int((c.plan.facts or {}).get("amount_inr") or 0)) if c.plan else "0"
    c.verdict = v
    a = v.get("answer")
    c.log(f"Answer from {emp}: {a}" + (f" (by {v['promised_date']})" if v.get("promised_date") else ""))
    if a == "promised" and v.get("promised_date") and c.ladder_step <= 2:
        pd = date.fromisoformat(v["promised_date"])
        c.next_action_at = (pd + timedelta(days=1)).isoformat()
        c.claim_draft = c.claim_draft or claim_text(c)
        await notify(c, line(c, "F_PROMISED", employer=emp, date=fmt_date(pd, c.language)))
        return
    if a == "paid":
        c.status = "closed"
        c.next_action_at = None
        await notify(c, line(c, "F_PAID", employer=emp))
        return
    c.claim_draft = claim_text(c)
    c.next_action_at = None
    c.ladder_step = max(c.ladder_step, 2)
    await notify(c, line(c, "F_CLAIM", employer=emp, amount=amount))

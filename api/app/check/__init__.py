"""Is this real? A message, link, sender or caller checked against India's rules, in code.

    report = await check(text, sender="", caller="")

rules.py holds the rules and their sources; live.py the lookups that need the internet.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Optional

from .. import directory
from . import live
from .rules import BRANDS, Check, Found, extract, official_for, run, verdict

log = logging.getLogger("roko.check")


@dataclass
class Report:
    verdict: str                      # scam | suspicious | no_red_flags | need_more
    checks: list[Check]
    found: Found
    brand: Optional[str] = None       # who the message claims to be from
    call: Optional[dict] = None       # the official number Roko could call, if there is one
    links_followed: list[dict] = field(default_factory=list)
    debit: Optional[dict] = None      # a bank debit alert: what it says and RBI's liability clock

    def public(self) -> dict:
        f = self.found
        return {
            "verdict": self.verdict,
            "checks": [c.public() for c in self.checks],
            "red": sum(1 for c in self.checks if c.status == "fail"),
            "amber": sum(1 for c in self.checks if c.status == "warn"),
            "brand": {"id": self.brand, "name": BRANDS[self.brand]["name"]} if self.brand else None,
            "found": {"links": [l["url"] for l in f.links], "header": f.header, "sender_phone": f.sender_phone,
                      "caller": f.caller, "phones": f.phones, "upi": f.upi},
            "links_followed": self.links_followed,
            "call": self.call,
            "debit": self.debit,
            # Suspected fraud (not money already gone) is reported to DoT's Chakshu; money gone goes to 1930.
            "report": {"chakshu": "https://sancharsaathi.gov.in/sfc/"} if self.verdict in ("scam", "suspicious") else None,
        }


def _call_for(brand: Optional[str]) -> Optional[dict]:
    if not brand or not BRANDS[brand].get("dir"):
        return None
    e = directory.get(BRANDS[brand]["dir"])
    if not e or not directory.dialable(e):
        return None
    n = directory.first_number(e) or {}
    return {"office_id": e["id"], "name": e["name"], "number": n.get("display"), "source": e.get("source")}


async def check(text: str, sender: str = "", caller: str = "", live_checks: bool = True,
                visitor: str = "", source: str = "web") -> Report:
    """visitor: who is checking (a hashed id, phone or IP), for the shared memory; empty skips it."""
    f = extract(text, sender, caller)
    followed: list[dict] = []
    if live_checks:
        # Short links: ask the shortener where they go, then check the destination like any other link.
        for l in list(f.links):
            if l["domain"] in live.SHORTENERS:
                dest, err = await live._safe(live.expand(l["url"]))
                if dest:
                    followed.append({"from": l["url"], "to": dest})
                    f2 = extract(dest)
                    f.links.extend(x for x in f2.links if x["domain"] != l["domain"])
    checks = run(f)
    if live_checks:
        doms = []
        for l in f.links:
            if l["domain"] not in doms and l["domain"] not in live.SHORTENERS and not official_for(l["domain"]) \
                    and not l["tld"] in ("bank.in", "gov.in", "nic.in"):
                doms.append(l["domain"])
        claims = bool(f.brands or f.claims_bank or f.claims_gov or f.claims_utility)
        results = await asyncio.gather(*(live.domain_checks(d, next(x["url"] for x in f.links if x["domain"] == d), claims)
                                         for d in doms[:3]))
        for r in results:
            checks.extend(r)
    brand = f.brands[0] if f.brands else None
    v = verdict(checks, f)
    registered = bool(f.header and f.header.get("suffix") in ("S", "T", "G"))
    from .. import money as _money
    if live_checks and v in ("no_red_flags", "need_more") and not registered and not _money.read_debit(text):
        # Not for a message from a registered sender (-S/-T/-G) or a bank's debit alert: a model
        # second-guessing a genuine bank message is a false alarm, and the debit clock is the point there.
        from .second import second_opinion
        extra = await second_opinion(text)
        if extra:
            checks.append(extra)
            v = "suspicious"           # a model can add caution; it can never make a verdict red or lower one
    if visitor:
        from . import memory
        try:
            # Other people's scam checks can warn (amber); they can never make the verdict "scam".
            checks.extend(memory.seen(f, visitor))
            memory.record(f, v, visitor, source)
            if v == "no_red_flags" and any(c.id == "community" for c in checks):
                v = "suspicious"
        except Exception:
            log.exception("scam memory failed; the check goes on without it")
    order = {"fail": 0, "warn": 1, "pass": 2, "skip": 3}
    checks.sort(key=lambda c: order[c.status])
    rep = Report(v, checks, f, brand, _call_for(brand) if v != "need_more" else None, followed)
    if v != "scam":
        # A genuine-looking debit alert: if the person didn't make this payment, the clock is already running.
        from datetime import datetime
        from .. import money
        from ..db import IST
        now = datetime.now(IST)
        alert = money.read_debit(text, now)
        if alert:
            try:
                at = datetime.fromisoformat(alert["when"]) if alert.get("when") else None
            except ValueError:
                at = None
            rep.debit = {**alert, "liability": money.liability(at, now)}
    return rep

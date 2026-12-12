"""Understanding: transcript in, validated structured fields out.

Chain: Claude Haiku → Gemini → rules. Whatever a model returns is checked by code before
the call flow sees it: numbers must actually appear in what the caller said, banks must
map to a known code, times must be in the recent past. An OTP never reaches a model.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import datetime, timedelta
from typing import Awaitable, Callable, Optional

from .. import budget
from ..banks import BANKS, match_bank
from ..config import settings
from ..models import NLUResult
from ..numbers import digit_string
from ..validators import clean_phone, validate_amount, validate_upi
from . import gemini, haiku, rules

log = logging.getLogger("roko.nlu")
CostFn = Callable[[str, float], Awaitable[None] | None]

PRICE = {  # USD per token, from docs/COSTS.md
    "haiku": (0.10 / 1e6, 0.50 / 1e6),
    "gemini": (0.10 / 1e6, 0.40 / 1e6),
}


def validate(res: NLUResult, text: str, expecting: Optional[str], now: datetime, base: NLUResult) -> NLUResult:
    """Code checks every value a model produced. Anything that fails is dropped, not repaired."""
    f = res.fields
    out: dict = {}
    spoken_digits = digit_string(text) + " " + re.sub(r"\D", "", text)

    if "amount_inr" in f:
        try:
            amt = int(round(float(f["amount_inr"])))
            if validate_amount(amt)[0]:
                out["amount_inr"] = amt
        except (TypeError, ValueError):
            pass
    if f.get("bank"):
        code = str(f["bank"]).upper()
        code = code if code in BANKS else match_bank(str(f["bank"]))
        if code:
            out["bank"] = code
    if f.get("fraud_time"):
        try:
            dt = datetime.fromisoformat(str(f["fraud_time"]).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=now.tzinfo)
            dt = dt.astimezone(now.tzinfo)
            if now - timedelta(days=30) <= dt <= now + timedelta(minutes=5):
                out["fraud_time"] = dt.isoformat(timespec="minutes")
        except (TypeError, ValueError):
            pass
    for key in ("transaction_ids", "scammer_phone"):
        if f.get(key):
            d = re.sub(r"\D", "", str(f[key]))
            if key == "scammer_phone":
                d = clean_phone(d) if len(d) > 10 else d
            if d and d in spoken_digits:   # the digits must really have been said
                out[key] = d
    if f.get("scammer_upi_id"):
        upi = str(f["scammer_upi_id"]).strip().lower().replace(" ", "")
        if validate_upi(upi)[0]:
            out["scammer_upi_id"] = upi
    if f.get("fraud_type") in ("upi", "card", "netbanking", "digital_arrest", "investment", "other"):
        out["fraud_type"] = f["fraud_type"]
    if f.get("unknown"):
        out["unknown"] = f["unknown"]

    # When Roko asked for digits, the rule parser's digits are the fallback.
    if expecting in ("transaction_ids", "scammer_phone") and expecting not in out and expecting in base.fields:
        out[expecting] = base.fields[expecting]
    if expecting == "scammer" and not ({"scammer_phone", "scammer_upi_id"} & out.keys()):
        for k in ("scammer_phone", "scammer_upi_id"):
            if k in base.fields:
                out[k] = base.fields[k]

    res.fields = out
    if res.correction:
        v = re.sub(r"\D", "", str(res.correction.get("value", "")))
        res.correction = {"position": res.correction.get("position", "last"), "value": v} if v else None
    if res.intent == "correction" and not res.correction and not (out.keys() - {"fraud_type"}):
        res.intent = "no"
    res.distress = max(0.0, min(1.0, res.distress))
    res.threat = res.threat or base.threat
    # The rule parser only overrides a model that heard nothing usable; a model that found a
    # report in "the CBI officer took 2 lakh" is not overruled by the word "officer".
    if base.intent == "ask_human" and res.intent in ("unclear", "off_topic") and not out:
        res.intent = "ask_human"
    return res


async def understand(text: str, *, expecting: Optional[str], now: datetime, context: Optional[dict] = None,
                     on_cost: Optional[CostFn] = None) -> NLUResult:
    base = rules.parse(text, expecting=expecting, now=now)
    if base.sensitive or not text.strip():
        return base   # an OTP never leaves this server
    context = context or {}
    chain = []
    if settings.anthropic_api_key and budget.ok("anthropic"):
        chain.append(("haiku", haiku.parse))
    if settings.gemini_api_key and budget.ok("gemini"):
        chain.append(("gemini", gemini.parse))
    for name, fn in chain:
        t0 = time.perf_counter()
        try:
            res = await asyncio.wait_for(fn(text, expecting=expecting, now=now, context=context),
                                         timeout=settings.nlu_timeout_s)
        except Exception as e:  # slow or down: next in chain
            log.warning("nlu %s failed: %s", name, repr(e)[:200])
            continue
        usage = res.fields.pop("_usage", {}) if isinstance(res.fields, dict) else {}
        if usage:
            pin, pout = PRICE[name]
            usd = usage.get("in", 0) * pin + usage.get("out", 0) * pout
            budget.add("anthropic" if name == "haiku" else "gemini", usd)
            if on_cost:
                r = on_cost(f"nlu_{name}", usd)
                if asyncio.iscoroutine(r):
                    await r
        res = validate(res, text, expecting, now, base)
        res.latency_ms = int((time.perf_counter() - t0) * 1000)
        return res
    base.latency_ms = 0
    return base

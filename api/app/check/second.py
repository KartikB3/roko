"""A model's second opinion, for messages the rules found nothing wrong with.

It can only add caution: at most an amber "suspicious", never a red "scam", and never lower a verdict.
Every run of 4+ digits (OTPs, account and card numbers, phone numbers) is masked before the text
leaves the server, so an OTP still never reaches a model.
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Optional

from ..config import settings
from .. import budget
from ..nlu.gemini import generate_json
from .rules import Check

log = logging.getLogger("roko.check.second")
TIMEOUT_S = 4.0
MIN_CONFIDENCE = 0.8

PROMPT = """You review a message someone in India received (SMS, WhatsApp or a call they describe). Simple rules
already found no red flags. Say whether it still looks like a scam or fraud attempt, using patterns common in
India (impersonating family or officials, fake refunds or prizes, pressure to pay or share codes, investment
or job traps). Digits are masked as #. Be conservative: ordinary personal, bank, delivery and service messages
are not scams. Reply in JSON: looks_like_scam (boolean), pattern (at most 15 plain English words naming the
trick, empty if none), confidence (0 to 1).

Message:
"""

SCHEMA = {"type": "OBJECT", "properties": {"looks_like_scam": {"type": "BOOLEAN"}, "pattern": {"type": "STRING"},
                                             "confidence": {"type": "NUMBER"}},
          "required": ["looks_like_scam", "pattern", "confidence"]}


def mask(text: str) -> str:
    return re.sub(r"\d{4,}", lambda m: "#" * len(m.group(0)), text or "")[:1500]


async def second_opinion(text: str) -> Optional[Check]:
    if not settings.gemini_api_key or not budget.ok("gemini") or len((text or "").strip()) < 25:
        return None
    try:
        data = await asyncio.wait_for(
            generate_json(settings.nlu_fallback_model, [{"text": PROMPT + mask(text)}], SCHEMA, TIMEOUT_S), TIMEOUT_S + 0.5)
    except Exception as e:
        log.info("second opinion skipped: %s", type(e).__name__)
        return None
    u = data.pop("_usage", {}) if isinstance(data, dict) else {}
    budget.add("gemini", u.get("promptTokenCount", 0) * 0.10 / 1e6 + u.get("candidatesTokenCount", 0) * 0.40 / 1e6)
    try:
        conf = float(data.get("confidence") or 0)
    except (TypeError, ValueError):
        conf = 0.0
    if not data.get("looks_like_scam") or conf < MIN_CONFIDENCE:
        return None
    pattern = re.sub(r"\s+", " ", str(data.get("pattern") or "")).strip()[:120] or "a common scam pattern"
    return Check("second_opinion", "Second opinion (AI)", "warn",
                 f"An AI reading of the message says it may be a trick: {pattern}. The rules above found nothing, so treat this as a caution, not proof.",
                 weight=1)

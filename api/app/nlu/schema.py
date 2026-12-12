"""The one contract between the language model and the call flow.

The model fills this schema; code validates every value before the flow sees it
(see nlu/__init__.py). The model never writes what Roko says.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from ..banks import BANKS
from ..models import NLUResult

SYSTEM = """You are the understanding step of Roko, an independent voice assistant in India that takes cyber-fraud reports from people who just lost money.
You never talk to the caller. You read one caller utterance (a speech-to-text transcript in Hindi, Marathi, English or a mix) and call record_understanding exactly once.

Rules:
- Extract only what the caller actually said in THIS utterance. Never guess or invent numbers. Leave out any field you are unsure of.
- amount_inr: rupees as an integer ("48 hazaar" = 48000, "dedh lakh" = 150000, "saadhe teen lakh" = 350000).
- fraud_time: when the money left the account, ISO 8601 with +05:30, resolved against "now" ("aadha ghanta pehle" = now minus 30 minutes; "6 baje" in the evening = 18:00 today).
- bank: the victim's own bank, as one of the listed codes. Payment apps (PhonePe, Google Pay, Paytm app) are not banks.
- transaction_id: digits only, exactly as spoken; do not fix, pad or reorder digits.
- scammer_upi_id: the UPI ID the money went to, lower case ("refund dot help at the rate ybl" = "refund.help@ybl").
- scammer_phone: the scammer's mobile number, digits only.
- intent: "yes"/"no" for answers to a yes-or-no question; "correction" when the caller corrects part of a detail Roko read back ("nahi, aakhri 7 hai" means correction_position "last", correction_value "7"); "answer" when they give the detail asked; "report" for their story; "ask_human" when they want a person or officer; "off_topic"; "unclear" for noise or a cut-off sentence.
- unknown: true when the caller says they don't know or don't have the detail Roko asked for.
- ongoing_contact: true if the scammer is still calling, messaging or asking for money or an OTP right now; false if the caller says no.
- sensitive: "otp", "pin" or "cvv" only if the caller is reading out such a code.
- threat: true for threats, extortion, sextortion or a child in danger.
- distress: 0 to 1, how panicked the caller sounds from their words.
- language: the main language of this utterance: "hi", "mr" or "en" (Hinglish is "hi").
- gloss_en: a short, faithful English translation of the utterance for the officer."""

TOOL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": ["report", "answer", "yes", "no", "correction", "ask_human", "off_topic", "unclear"]},
        "language": {"type": "string", "enum": ["hi", "mr", "en"]},
        "amount_inr": {"type": "integer"},
        "fraud_time": {"type": "string", "description": "ISO 8601 with +05:30"},
        "bank": {"type": "string", "enum": sorted(BANKS)},
        "transaction_id": {"type": "string"},
        "scammer_upi_id": {"type": "string"},
        "scammer_phone": {"type": "string"},
        "fraud_type": {"type": "string", "enum": ["upi", "card", "netbanking", "digital_arrest", "investment", "other"]},
        "unknown": {"type": "boolean"},
        "correction_position": {"type": "string", "enum": ["first", "last"]},
        "correction_value": {"type": "string"},
        "ongoing_contact": {"type": "boolean"},
        "sensitive": {"type": "string", "enum": ["otp", "pin", "cvv", "none"]},
        "threat": {"type": "boolean"},
        "distress": {"type": "number"},
        "gloss_en": {"type": "string"},
    },
    "required": ["intent", "language", "distress", "gloss_en"],
}


def user_payload(text: str, *, expecting: Optional[str], now: datetime, context: dict) -> str:
    return json.dumps({
        "now": now.isoformat(timespec="minutes"),
        "roko_just_asked": context.get("last_question_en"),
        "listening_for": expecting,
        "known_so_far": context.get("known", {}),
        "utterance": text,
    }, ensure_ascii=False)


def to_result(data: dict, source: str, expecting: Optional[str]) -> NLUResult:
    fields: dict[str, Any] = {}
    for k in ("amount_inr", "fraud_time", "bank", "scammer_upi_id", "scammer_phone", "fraud_type"):
        if data.get(k) not in (None, "", 0):
            fields[k] = data[k]
    if data.get("transaction_id"):
        fields["transaction_ids"] = data["transaction_id"]
    if data.get("unknown"):
        fields["unknown"] = "scammer" if expecting in ("scammer", "scammer_phone", "scammer_upi_id") else (expecting or "unknown")
    correction = None
    if data.get("correction_value"):
        correction = {"position": data.get("correction_position") or "last", "value": str(data["correction_value"])}
    sens = data.get("sensitive")
    return NLUResult(
        intent=data.get("intent") or "unclear",
        language=data.get("language") if data.get("language") in ("hi", "mr", "en") else "hi",
        fields=fields,
        correction=correction,
        ongoing_contact=data.get("ongoing_contact"),
        sensitive=sens if sens in ("otp", "pin", "cvv") else None,
        distress=float(data.get("distress") or 0.0),
        threat=bool(data.get("threat")),
        gloss_en=data.get("gloss_en"),
        source=source,
    )

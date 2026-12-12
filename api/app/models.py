"""The complaint schema every part of Roko shares."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

Status = Literal["missing", "heard", "confirmed", "unverified"]
Lang = Literal["hi", "en", "mr", "kn", "te"]

SLOT_FIELDS = [
    "fraud_type", "amount_inr", "fraud_time", "bank", "transaction_ids",
    "scammer_upi_id", "scammer_phone", "account_last4", "callback_number",
]
DIGIT_FIELDS = {"transaction_ids", "scammer_phone"}
READBACK_FIELDS = {"amount_inr", "transaction_ids", "scammer_upi_id", "scammer_phone"}


def mask_msisdn(n: Optional[str]) -> Optional[str]:
    """+919812345678 -> +91••••••5678. Full numbers never reach a screen or a replay."""
    if not n or len(n) < 8:
        return n
    return n[:3] + "•" * (len(n) - 7) + n[-4:]


class Slot(BaseModel):
    value: Any = None
    status: Status = "missing"
    attempts: int = 0


class TxnCandidate(BaseModel):
    ref: str
    amount_inr: int
    at: str
    channel: str = "upi"
    beneficiary: str
    beneficiary_bank: Optional[str] = None


class Complaint(BaseModel):
    call_id: str
    channel: str = "web"
    language: Lang = "hi"
    caller_msisdn: Optional[str] = None
    fraud_type: Slot = Field(default_factory=Slot)
    amount_inr: Slot = Field(default_factory=Slot)
    fraud_time: Slot = Field(default_factory=Slot)
    bank: Slot = Field(default_factory=Slot)
    transaction_ids: Slot = Field(default_factory=Slot)
    scammer_upi_id: Slot = Field(default_factory=Slot)
    scammer_phone: Slot = Field(default_factory=Slot)
    account_last4: Slot = Field(default_factory=Slot)
    callback_number: Slot = Field(default_factory=Slot)
    matched_txns: list[TxnCandidate] = Field(default_factory=list)
    ongoing_contact: Optional[bool] = None
    consent_at: Optional[str] = None
    story_original: str = ""
    summary_en: str = ""
    handoff_reason: Optional[str] = None
    ack_no: Optional[str] = None

    def slot(self, name: str) -> Slot:
        return getattr(self, name)

    def public(self) -> dict:
        """The complaint as shown on screens, logs and replays: caller numbers masked."""
        d = self.model_dump(mode="json")
        d["caller_msisdn"] = mask_msisdn(d.get("caller_msisdn"))
        cb = d.get("callback_number") or {}
        if cb.get("value"):
            cb["value"] = mask_msisdn(cb["value"])
        return d

    def ready_to_file(self) -> bool:
        core = all(self.slot(f).status in ("heard", "confirmed") for f in ("amount_inr", "fraud_time", "bank"))
        ident = bool(self.matched_txns) or any(
            self.slot(f).status in ("confirmed", "unverified") and self.slot(f).value
            for f in ("transaction_ids", "scammer_upi_id", "scammer_phone"))
        return core and ident


class NLUResult(BaseModel):
    intent: Literal["report", "answer", "yes", "no", "correction", "ask_human", "off_topic", "unclear"] = "answer"
    language: Lang = "hi"
    fields: dict[str, Any] = Field(default_factory=dict)
    correction: Optional[dict[str, Any]] = None
    ongoing_contact: Optional[bool] = None
    sensitive: Optional[str] = None
    distress: float = 0.0
    threat: bool = False
    gloss_en: Optional[str] = None
    source: str = "rules"
    latency_ms: Optional[int] = None

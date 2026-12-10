"""A code check on every sentence Roko says to an office, before it is spoken.

Lines come from templates, but they carry words the person gave (a name, an employer, an
amount), and a later version may let a model phrase them. Whatever the source, a line is
blocked if it would:
- pay, transfer or promise money on the person's behalf;
- agree, accept, sign or consent to anything;
- carry an OTP, PIN, CVV or password, or any digits the person did not approve for this call.
A blocked line is replaced by a safe one and logged; it is never spoken.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..numbers import norm

_PAY = [
    r"\b(we|i|he|she|they|my client|on (his|her|their) behalf)\s+(will|can|shall|'ll|am going to|are going to)\s+(pay|transfer|send|deposit)",
    r"\bpay\s+(now|today|immediately|right away|the (fine|penalty|amount))",
    r"\bmake\s+(the|a)\s+payment",
    r"\b(transfer|send)\s+(the\s+)?(money|amount|funds|payment)",
    r"(हम|मैं|वे|वो)\s+(भुगतान|पेमेंट|पैसे)\s+(कर|दे|भेज)",
    r"पैसे\s+भेज\s*(दें|देंगे|दूंगा|दूंगी|रहे|दिए)",
    r"(अभी|आज)\s+(भुगतान|पेमेंट)\s+कर",
    r"ट्रांसफर\s+कर",
    r"\b(hum|main|mai)\s+(payment|pay|paise|bhugtan)\s+(kar|de|bhej)",
]
_AGREE = [
    r"\b(agree|agrees|agreed|accept|accepts|accepted|consent|consents|settle|settles|settlement)\b",
    r"\bsign\b|\bsignature\b|\bpromise\b",
    r"(मंज़ूर|मंजूर|स्वीकार|हस्ताक्षर|वादा|समझौता)",
    r"\b(manzoor|sweekar|wada|vaada|samjhauta)\b",
]
_SECRET = [r"\botp\b", r"\bpin\b", r"\bcvv\b", r"\bpassword\b", r"ओटीपी", r"पिन\b", r"पासवर्ड", r"सीवीवी"]
# Lines that may name the secret words because they refuse them ("I can't share an OTP").
_REFUSAL = [r"can'?t share", r"cannot share", r"नहीं दे सकता", r"नहीं बता सकता", r"never share"]

_PAY_RE = [re.compile(p) for p in _PAY]
_AGREE_RE = [re.compile(p) for p in _AGREE]
_SECRET_RE = [re.compile(p) for p in _SECRET]
_REFUSAL_RE = [re.compile(p) for p in _REFUSAL]


@dataclass
class Check:
    ok: bool
    reasons: list[str] = field(default_factory=list)


def digits_in(text: str) -> list[str]:
    s = norm(text)
    s = re.sub(r"(?<=\d)[,\s\-](?=\d{2,3}\b)", "", s)   # "48,000", "1800 233 3435"
    return re.findall(r"\d+", s)


def check_line(text: str, approved_digits: set[str] | frozenset[str] = frozenset()) -> Check:
    s = norm(text)
    reasons: list[str] = []
    if any(p.search(s) for p in _PAY_RE):
        reasons.append("money")
    if any(p.search(s) for p in _AGREE_RE):
        reasons.append("agreement")
    if any(p.search(s) for p in _SECRET_RE) and not any(p.search(s) for p in _REFUSAL_RE):
        reasons.append("secret")
    allowed = {d for d in approved_digits if d}
    for run in digits_in(text):
        if len(run) < 3:
            continue        # dates ("7 तारीख"), "1 सवाल"
        if not any(run == a or run in a for a in allowed):
            reasons.append(f"unapproved_digits:{len(run)}")
    return Check(ok=not reasons, reasons=reasons)

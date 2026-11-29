from datetime import datetime

import pytest

from app.flow import IST
from app.nlu import rules
from app.nlu import validate
from app.models import NLUResult

NOW = datetime(2026, 11, 30, 18, 40, tzinfo=IST)


@pytest.mark.parametrize("text,lang", [
    ("Mere account se paise kat gaye", "hi"),
    ("मेरे खाते से पैसे कट गए हैं", "hi"),
    ("माझ्या खात्यातून पैसे गेले आहेत", "mr"),
    ("Money was taken from my account", "en"),
])
def test_language(text, lang):
    assert rules.detect_language(text) == lang


@pytest.mark.parametrize("text,kind", [
    ("OTP hai 4 8 2 9 1 7", "otp"),
    ("मेरा ओटीपी चार आठ दो नौ एक सात है", "otp"),
    ("482917 otp aaya hai", "otp"),
    ("my pin is 4567", "pin"),
    ("Bank wala ban ke call aaya, OTP le liya, mere SBI account se 48,000 kat gaye", None),
    ("OTP aaya tha, maine de diya", None),
])
def test_sensitive(text, kind):
    assert rules.sensitive(text) == kind


def test_redact_removes_digits():
    assert "4" not in rules.redact("OTP hai 4 8 2 9")
    assert "चार" not in rules.redact("ओटीपी चार आठ दो नौ")


@pytest.mark.parametrize("text,expecting,intent", [
    ("haan wahi hai", "confirm", "yes"),
    ("हाँ जी", "consent", "yes"),
    ("होय", "consent", "yes"),
    ("हाँ।", "consent", "yes"),
    ("नहीं।", "confirm", "no"),
    ("nahi", "confirm", "no"),
    ("नहीं, आखिरी 7 है", "transaction_ids", "correction"),
    ("mujhe officer se baat karni hai", None, "ask_human"),
])
def test_intents(text, expecting, intent):
    assert rules.parse(text, expecting=expecting, now=NOW).intent == intent


def test_unknown_and_digits():
    r = rules.parse("pata nahi", expecting="transaction_ids", now=NOW)
    assert r.fields == {"unknown": "transaction_ids"}
    r = rules.parse("nau aath saat chhah paanch chaar teen do ek shunya", expecting="scammer", now=NOW)
    assert r.fields["scammer_phone"] == "9876543210"


def test_model_output_is_checked_by_code():
    base = rules.parse("UTR hai 412789032561", expecting="transaction_ids", now=NOW)
    model = NLUResult(intent="answer", fields={"transaction_ids": "412789032569", "amount_inr": -5,
                                              "bank": "STATE BANK", "fraud_time": "2031-01-01T10:00:00+05:30"})
    out = validate(model, "UTR hai 412789032561", "transaction_ids", NOW, base)
    # the invented digits, the negative amount and the future time are all dropped;
    # the rule parser's digits are used instead, and the bank alias is normalised
    assert out.fields == {"transaction_ids": "412789032561", "bank": "SBI"}

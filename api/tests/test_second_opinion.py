"""The model's second opinion can only add caution, and never sees an OTP."""
import pytest

from app import check as C
from app.check import second
from app.config import settings


def test_digits_are_masked_before_the_model_sees_them():
    assert second.mask("Your OTP is 482913, a/c 1234567890") == "Your OTP is ######, a/c ##########"


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test")
    seen = {}

    def answer(reply):
        async def fake(model, parts, schema, timeout, system=None):
            seen["text"] = parts[0]["text"]
            return dict(reply)
        monkeypatch.setattr(second, "generate_json", fake)
        return seen
    monkeypatch.setattr(C.live, "domain_checks", lambda *a, **k: _none())
    return answer


async def _none():
    return []


async def test_it_can_raise_a_clean_message_to_amber_only(model):
    seen = model({"looks_like_scam": True, "pattern": "fake relative asking for money", "confidence": 0.93})
    r = await C.check("Hi aunty, it's Rohan, I'm stuck at the airport, can you help me with a little money today", live_checks=True)
    assert r.verdict == "suspicious" and any(c.id == "second_opinion" and c.status == "warn" for c in r.checks)
    assert "Rohan" in seen["text"]


async def test_low_confidence_or_no_changes_nothing(model):
    model({"looks_like_scam": True, "pattern": "maybe", "confidence": 0.5})
    r = await C.check("Meeting moved to 4 pm tomorrow, see you at the office near the station", live_checks=True)
    assert r.verdict in ("no_red_flags", "need_more")


async def test_it_never_runs_on_a_red_verdict(model):
    seen = model({"looks_like_scam": False, "pattern": "", "confidence": 0.99})
    r = await C.check("Tell me the OTP you just received or your account will be blocked", caller="9876501234", live_checks=True)
    assert r.verdict == "scam" and "text" not in seen


async def test_no_second_opinion_on_a_registered_sender_or_a_debit_alert(model):
    seen = model({"looks_like_scam": True, "pattern": "anything", "confidence": 0.99})
    r = await C.check("Rs 15,000.00 debited from A/c XX4821 by UPI to fraud.pay@ybl. UPI Ref 634512345678 -Axis Bank",
                      sender="AX-AXISBK-S", live_checks=True)
    assert r.verdict == "no_red_flags" and "text" not in seen
    r = await C.check("Rs 15,000.00 debited from A/c XX4821 by UPI to fraud.pay@ybl. UPI Ref 634512345678 -Axis Bank", live_checks=True)
    assert r.verdict != "suspicious" and "text" not in seen

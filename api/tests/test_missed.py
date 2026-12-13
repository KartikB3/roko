"""Missed call, free ring-back: refused unanswered, rung back once a day, nothing before a yes."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from app import twilio
from app.config import settings
from app.db import DB
from app.help import cases as C


@pytest.fixture
def rang(monkeypatch, tmp_path):
    C.init(DB(tmp_path / "m.db"))
    monkeypatch.setattr(settings, "twilio_auth_token", "")
    monkeypatch.setattr(settings, "missed_calls", True)
    monkeypatch.setattr(settings, "missed_delay_s", 0.0)
    calls = []

    async def fake_call_me(phone, **kw):
        calls.append((phone, kw))
        return "cm-x"
    monkeypatch.setattr(twilio, "call_me", fake_call_me)
    return calls


def post(client, frm):
    return client.post("/twilio/missed", data={"From": frm, "CallSid": "CA1"})


def test_missed_call_is_refused_and_rung_back_once(rang):
    from app.main import app
    with TestClient(app) as client:
        r = post(client, "+919812312345")
        assert r.status_code == 200 and "<Reject" in r.text and "<Connect" not in r.text
        post(client, "+919812312345")                 # twice the same day: one ring-back
        post(client, "+14155550100")                  # not an Indian mobile: never
        post(client, "+911123456789")                 # a landline: never
        asyncio.run(asyncio.sleep(0.05))
    assert [c[0] for c in rang] == ["+919812312345"] and rang[0][1]["missed"] is True


def test_missed_calls_off_still_refuses_and_never_rings(rang, monkeypatch):
    monkeypatch.setattr(settings, "missed_calls", False)
    from app.main import app
    with TestClient(app) as client:
        assert "<Reject" in post(client, "+919812312345").text
    assert rang == []


async def test_ring_back_asks_first_and_stops_on_no(tmp_path):
    from tests.test_help import Help
    h = Help(tmp_path)
    h.case.details["missed_call"] = True
    await h.flow.start()
    assert h.says() == ["P_MISSED_ASK"]
    assert await h.turn("nahi, maine koi call nahi kiya") == ["P_MISSED_BYE"] and h.flow.ended


async def test_ring_back_on_yes_starts_the_help_line(tmp_path):
    from tests.test_help import Help
    h = Help(tmp_path)
    h.case.details["missed_call"] = True
    await h.flow.start()
    assert await h.turn("haan") == ["P_GREET"] and h.flow.state == "STORY"


async def test_with_a_stage_phone_the_bank_and_the_son_are_played_there_never_dialled(tmp_path, monkeypatch):
    from tests.test_help import Help
    monkeypatch.setattr(settings, "outcall_mode", "live")
    h = Help(tmp_path, lang="en")
    h.case.details.update({"live": "offices", "missed_call": True, "demo_office_phone": "+919812312345"})
    assert not C.calls_live(h.case, office=True)          # Axis is never dialled for real
    await h.flow.start()
    await h.turn("yes")
    await h.turn("Fifteen thousand rupees went from my Axis Bank account, I didn't send it")
    out = await h.turn("Priya")
    assert "P_PLAN_STAGE" in out and "P_PLAN_DEMO" not in out


async def test_ring_back_goes_on_unless_a_clear_no(tmp_path):
    from tests.test_help import Help
    for reply in ["haan ji bolo", "yes I did", "हम्म"]:
        h = Help(tmp_path / reply.replace(" ", "_"))
        h.case.details["missed_call"] = True
        await h.flow.start()
        assert await h.turn(reply) == ["P_GREET"], reply


async def test_the_son_story_as_the_phone_heard_it_on_13_dec(tmp_path):
    from tests.test_help import Help
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("मेरे बेटे के नाम से मैसेज आया था मम्मी आप से डार्ट हो गया 50000 भेजो इस नंबर पर एक दो तीन चार")
    assert out[-1] == "K_OFFER"

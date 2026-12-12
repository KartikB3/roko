"""Money already gone: Roko calls the bank's official line, gets through its menu, tells the
person who answers what happened in one checked sentence, and joins the customer in. Nothing
simulated on this path; the complaint details for 1930 are shown, never sent."""
import asyncio

import pytest

from app.config import settings
from app.outcall import dialer, ivr
from app.outcall.guard import check_line
from test_help import Help, phone_legs, phone_office

STORY = "Mere Axis Bank account se 15,000 kat gaye shaam 6:40 baje, link pe click kiya tha, fraud.pay@ybl ko gaya"
STORY_EN = "15,000 rupees went from my Axis Bank account at 6:40 pm after I clicked a link, it went to fraud.pay@ybl"


async def _settle():
    for _ in range(30):
        await asyncio.sleep(0.01)


@pytest.fixture(autouse=True)
def no_key_tones(monkeypatch):
    async def fake_send_digits(oc, key):
        oc.sent = getattr(oc, "sent", []) + [key]
    monkeypatch.setattr(dialer, "send_digits", fake_send_digits)


async def _to_plan(h, story=STORY):
    await h.flow.start()
    out = await h.turn(story)
    assert out[0] == "P_MONEY_GONE" and h.case.situation == "money_gone"
    out = out[1:] or await h.turn("Kartik")
    if out == ["P_ASK_NAME"]:
        out = await h.turn("Kartik")
    return out


async def test_axis_plan_uses_the_official_landline_and_shows_the_complaint(tmp_path):
    h = Help(tmp_path)
    out = await _to_plan(h)
    assert out == ["P_FRAUD_CLOCK", "P_PLAN_FRAUD", "P_PLAN_DEMO"]
    p = h.case.plan
    assert p.purpose == "fraud" and p.office_id == "axis" and p.dial == "+912267987700"
    assert p.source == "https://www.axis.bank.in/bank-smart/phone-banking" and p.facts["amount_inr"] == 15000
    complaint = next(pl["text"] for k, pl in h.events if k == "complaint")
    assert "15,000" in complaint and "fraud.pay@ybl" in complaint and "Axis Bank" in complaint
    assert "OTP" in h.texts()[-2] and "6798 7700" in h.texts()[-2]
    d = h.case.details
    assert d["liability"]["band"] == "zero" and d["liability"]["source"].startswith("https://rbi.org.in")
    assert "Rs 15,000" in d["dispute_letter"] and "Axis Bank" in d["dispute_letter"] and "cms.rbi.org.in" in d["ombudsman"]
    assert "Sent to UPI ID fraud.pay@ybl" in complaint


async def test_a_read_out_debit_alert_fills_amount_and_bank(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("I got this SMS and I didn't make this payment: Rs 8,500.00 debited from A/c XX4821 by UPI to "
                       "quick.cash@ybl, UPI Ref 634512345678 -Axis Bank")
    assert out[0] == "P_MONEY_GONE" and "P_FRAUD_ASK_BANK" not in out and "P_FRAUD_ASK_AMOUNT" not in out
    d = h.case.details
    assert d["amount_inr"] == 8500 and d["office_id"] == "axis" and d["debit"]["ref"] == "634512345678"


async def test_phone_call_gets_through_the_menu_reports_and_joins_the_customer(tmp_path):
    h = Help(tmp_path, lang="en")
    joined = phone_legs(h)
    await _to_plan(h, STORY_EN)
    out = await h.turn("yes")
    assert out == ["P_CALLING", "P_FRAUD_1930"]
    oc = await phone_office(h)
    assert oc.state == "MENU"
    await h.office_says("Welcome to Axis Bank. Press 1 for English. Hindi ke liye 2 dabaiye.")
    await h.office_says("To report fraud or an unauthorised transaction press 2. For account balance press 3.")
    assert oc.sent == ["1", "2"]
    out = await h.office_says("Good evening, this is Rahul, how may I help you?")
    assert out == ["O_INTRO_FRAUD", "O_FRAUD_CONNECTING"] and oc.verdict["join"] is True and joined == [oc.id]
    intro = [t["text"] for t in oc.transcript if t.get("key") == "O_INTRO_FRAUD"][0]
    assert "AI" in intro and "15,000" in intro and "18:40" in intro and oc.blocked == 0
    await _settle()
    assert "P_JOIN_BANK" in h.says() and h.flow.ended


async def test_browser_office_hears_the_report_and_the_person_is_told_to_call(tmp_path):
    h = Help(tmp_path, lang="en")
    await _to_plan(h, STORY_EN)
    await h.turn("yes")
    oc = h.office()
    await oc.answer()
    await _settle()
    keys = [t["key"] for t in oc.transcript if t["who"] == "roko"]
    assert keys == ["O_INTRO_FRAUD", "O_FRAUD_THEY_CALL"] and oc.verdict["reason"] == "told"
    assert "P_FRAUD_CALL_THEM" in h.says() and not h.flow.ended


async def test_nobody_answers_means_call_them_yourself(tmp_path):
    h = Help(tmp_path, lang="en")
    await _to_plan(h)
    await h.turn("yes")
    await h.office().hung_up()
    await _settle()
    assert "P_FRAUD_NOT_THROUGH" in h.says()


async def test_bank_and_amount_are_asked_when_missing(tmp_path):
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    out = await h.turn("Money was taken from my account, someone called pretending to be the bank")
    assert out == ["P_MONEY_GONE", "P_FRAUD_ASK_BANK"]
    assert await h.turn("Axis") == ["P_FRAUD_ASK_AMOUNT"]
    assert await h.turn("about 12,500 rupees") == ["P_ASK_NAME"]
    assert await h.turn("Kartik") == ["P_FRAUD_CLOCK", "P_PLAN_FRAUD", "P_PLAN_DEMO"]


async def test_practice_mode_hands_over_to_the_report_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "money_gone_flow", "practice")
    h = Help(tmp_path)
    got = []

    async def switch(text):
        got.append(text)
    h.flow.on_switch = switch
    await h.flow.start()
    await h.turn(STORY)
    assert got and "15,000" in got[0] and h.case.plan is None


def test_the_report_sentence_passes_the_guard_only_with_the_approved_amount():
    line = "They are reporting a payment of ₹15,000 from their account that they didn't make at 18:40 today."
    assert check_line(line, {"15000", "1840"}).ok
    assert not check_line(line.replace("15,000", "95,000"), {"15000", "1840"}).ok


def test_fraud_calls_head_for_the_block_desk_checks_never_do():
    p = ivr.read("To block your card press 2. For account balance press 3. To speak to an executive press 9.")
    assert ivr.choose(p, "en", {"lang"}, "fraud")[0] == "2"
    assert ivr.choose(p, "en", {"lang"}, "verify")[0] == "9"

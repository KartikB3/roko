"""Phone menus, read by code: which key gets Roko towards a person."""
import pytest

from app.outcall.ivr import choose, read


@pytest.mark.parametrize("text,lang,key", [
    ("Welcome to State Bank of India. For English, press 1. Hindi ke liye 2 dabaiye.", "en", "1"),
    ("Welcome to State Bank of India. For English, press 1. हिंदी के लिए 2 दबाएं।", "hi", "2"),
    ("To report a fraudulent or unauthorised transaction press 1. For account balance press 2. To block your card press 3.", "en", "1"),
    ("For balance enquiry press 1, for loans press 2, to speak to a customer care executive press 9.", "en", "9"),
    ("Press 1 to block your debit card. Press 2 for credit card offers. For other queries press 0.", "en", "0"),
    ("अपने खाते की जानकारी के लिए 1 दबाएं। ग्राहक सेवा अधिकारी से बात करने के लिए 9 दबाएं।", "hi", "9"),
    ("Press star to repeat this menu. Press hash to go back.", "en", "*"),
])
def test_menu_keys(text, lang, key):
    p = read(text)
    assert p.kind == "menu"
    got = choose(p, lang, set())
    assert got and got[0] == key, (p.options, got)


def test_language_is_chosen_once():
    p = read("For English press 1. Hindi ke liye 2 dabaiye. To speak to an executive press 9.")
    assert choose(p, "en", set())[0] == "1"
    assert choose(p, "en", {"lang"})[0] == "9"


def test_nothing_safe_to_press_means_wait():
    p = read("To block your card press 1. For balance press 2. For loan offers press 3.")
    assert p.kind == "menu" and choose(p, "en", {"lang"}) is None


@pytest.mark.parametrize("text,kind", [
    ("Good morning sir, this is Priya from HDFC Bank, how may I help you?", "human"),
    ("Namaste, main Rahul bol raha hoon, aapki kya madad kar sakta hoon?", "human"),
    ("Hello?", "human"),
    ("Your call is important to us. All our executives are busy. Please stay on the line.", "hold"),
    ("This call may be recorded for quality purposes.", "hold"),
    ("Please enter your 16 digit card number followed by hash.", "input"),
    ("Kripya apna account number daalein", "input"),
    ("Thank you for calling.", "other"),
])
def test_prompt_kinds(text, kind):
    assert read(text).kind == kind


async def test_a_bank_call_goes_through_its_menu_to_a_person(tmp_path, monkeypatch):
    """On a real phone line to a bank: menu, keys, hold, then a person and the usual question."""
    from tests.test_help import Help
    from app.outcall import dialer
    pressed = []

    async def fake_send_digits(oc, digits):
        pressed.append(digits)
        oc.reconnecting = True
        oc.reconnecting = False                      # the stream comes straight back in the test
    monkeypatch.setattr(dialer, "send_digits", fake_send_digits)
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    await h.turn("I got an SMS from SBI saying my YONO account will be blocked today unless I update KYC")
    await h.turn("I don't know")
    await h.turn("Ravi")
    await h.turn("yes")
    oc = h.office()
    assert oc.plan.menu
    oc.leg, oc.twilio_sid = "phone", "CA" + "2" * 32
    await oc.answer()
    assert oc.state == "MENU" and [t["key"] for t in oc.transcript if t["who"] == "roko"] == []   # listens first
    await h.office_says("Welcome to State Bank of India. For English press 1. Hindi ke liye 2 dabaiye.")
    await h.office_says("To report an unauthorised transaction press 1. For balance press 2. To block your card press 3.")
    await h.office_says("Your call is important to us. Please stay on the line.")
    assert pressed == ["1", "1"] and oc.state == "MENU_HOLD"
    out = await h.office_says("Good afternoon, this is Meera from SBI, how may I help you?")
    assert out[:2] == ["O_INTRO", "O_ASK"]
    await h.office_says("No madam, SBI never sends KYC links by SMS, that is fraud")
    await h.office_says("No reference")
    assert oc.verdict["answer"] == "no" and "P_VERDICT_FAKE" in h.says()


async def test_a_menu_that_only_wants_an_account_number_is_given_up_honestly(tmp_path, monkeypatch):
    from tests.test_help import Help
    from app.outcall import dialer

    async def fake_send_digits(oc, digits):
        return None
    monkeypatch.setattr(dialer, "send_digits", fake_send_digits)
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    await h.turn("HDFC sent me an SMS that my account will be blocked, update KYC")
    await h.turn("I don't know")
    await h.turn("Ravi")
    await h.turn("yes")
    oc = h.office()
    oc.leg, oc.twilio_sid = "phone", "CA" + "3" * 32
    await oc.answer()
    for _ in range(3):
        await h.office_says("Please enter your 16 digit card number or customer ID followed by hash")
    assert oc.verdict["answer"] == "need_person" and oc.verdict["reason"] == "menu_needs_account"
    assert "P_VERDICT_PERSON" in h.says()

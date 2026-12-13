"""The help line end to end, with the office side played in code: is this message real,
wages owed (with a follow-up a week later), a threat (calling family), and the guard."""
import asyncio

import pytest

from app.config import settings
from app.db import DB
from app.govclient import GovClient
from app.help import cases as C
from app.help import followup
from app.help.flow import HelpFlow
from app.help.understand import parse, understand
from app.outcall import dialer
from app.outcall.guard import check_line
from app.outcall.hear import hear_rules
from app.outcall.office import OFFICE_CALLS


class Help:
    def __init__(self, tmp_path, lang="hi"):
        C.init(DB(tmp_path / "t.db"))
        followup.init(GovClient(""))
        self.events: list[tuple[str, dict]] = []
        self.case = C.new_case("web-test", lang, "+919812345678")
        self.lock = asyncio.Lock()
        self.sms: list[str] = []
        self.flow = HelpFlow(self.case, self.emit, lock=self.lock, dial=dialer.place, sms=self.send_sms)

    async def emit(self, kind, payload):
        self.events.append((kind, payload))

    async def send_sms(self, to, body):
        self.sms.append(body)

    def says(self, since=0):
        return [p["key"] for k, p in self.events[since:] if k == "say"]

    def texts(self, since=0):
        return [p["text"] for k, p in self.events[since:] if k == "say"]

    async def turn(self, text):
        m = len(self.events)
        said = await understand(text, expecting=self.flow.expecting_for_nlu())
        async with self.lock:
            await self.flow.on_said(text, said)
        return self.says(m)

    def office(self):
        return self.flow.office_call

    async def office_says(self, text):
        oc = self.office()
        m = len(oc.transcript)
        await oc.on_text(text)
        for _ in range(20):
            await asyncio.sleep(0.01)
        return [t["key"] for t in oc.transcript[m:] if t["who"] == "roko"]


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "outcall_mode", "demo")
    monkeypatch.setattr(settings, "office_test_number", "")
    OFFICE_CALLS.clear()


async def test_fake_electricity_message_is_checked_with_msedcl(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    assert h.says() == ["P_GREET"]
    out = await h.turn("Bijli katne ka message aaya hai MSEDCL ke naam se, aaj raat 9:30 baje connection kat jayega")
    assert out == ["P_ASK_FACT"] and h.case.situation == "is_this_real"
    out = await h.turn("Consumer number 1700 1234 5678 hai")
    assert out == ["P_ASK_NAME"] and h.case.details["fact"]["value"] == "170012345678"
    out = await h.turn("Kartik")
    assert out == ["P_PLAN", "P_PLAN_DEMO"]
    plan = h.case.plan
    assert plan.office_id == "msedcl" and plan.number_display == "1912" and "mahadiscom.in" in h.texts()[-2]
    assert "170012345678" in plan.question_hi and h.case.status == "awaiting_approval"
    out = await h.turn("haan kar do")
    assert out == ["P_CALLING"] and h.case.status == "calling"
    oc = h.office()
    assert oc.state == "RINGING" and oc.leg == "browser"
    await oc.answer()
    keys = [t["key"] for t in oc.transcript]
    assert keys == ["O_INTRO", "O_ASK"]
    assert "AI" in oc.transcript[0]["text"] and "Kartik" in oc.transcript[0]["text"]
    out = await h.office_says("Is consumer number par koi bakaya nahi hai, aur hum aise message nahi bhejte, ye fraud hai")
    assert out == ["O_REF_ASK"]
    out = await h.office_says("Complaint number 4471 2093 hai")
    assert out == ["O_BYE"]
    assert oc.verdict["answer"] == "no" and oc.verdict["reference"] == "44712093"
    assert h.says()[-3:] == ["P_VERDICT_FAKE", "P_REFERENCE", "P_ANYTHING_ELSE"]
    assert h.case.status == "answered" and h.case.calls[-1]["verdict"]["answer"] == "no"
    office_events = [p["kind"] for k, p in h.events if k == "office"]
    assert "office_ring" in office_events and "office_verdict" in office_events


async def _to_no_answer(tmp_path, lang="hi", monkeypatch=None):
    """An "Is this real?" call where the office doesn't pick up."""
    from app.outcall.hear import Heard
    h = Help(tmp_path, lang)
    await h.flow.start()
    await h.turn("Bijli katne ka message aaya hai MSEDCL ke naam se, aaj raat 9:30 baje connection kat jayega")
    await h.turn("Consumer number 1700 1234 5678 hai")
    await h.turn("Kartik")
    await h.turn("haan kar do")
    m = len(h.events)
    await h.office().finish(Heard(answer="no_answer"), reason="no_answer", say_bye=False)
    await _settle()
    return h, m


async def _settle(n=30):
    for _ in range(n):
        await asyncio.sleep(0.01)


def _newest_office_call(exclude):
    return [oc for oc in OFFICE_CALLS.values() if oc is not exclude][-1]


@pytest.mark.parametrize("lang", ["hi", "en", "mr"])
async def test_office_that_never_picks_up_offers_one_retry_and_no_means_no(tmp_path, lang):
    h, m = await _to_no_answer(tmp_path, lang)
    assert h.says(m) == ["P_RETRY_ASK"] and h.flow.state == "RETRY_CONSENT"
    n = len(h.events)
    calls = len(OFFICE_CALLS)
    assert await h.turn("nahi rehne do") == ["P_NO_ANSWER", "P_ANYTHING_ELSE"]
    line = h.texts(n)[0]
    assert "1912" in line and "{" not in line
    for promise in ("try again", "फिर कोशिश", "पुन्हा प्रयत्न"):
        assert promise not in line
    await _settle()
    assert len(OFFICE_CALLS) == calls and h.case.details["retry"]["state"] == "declined"


async def test_retry_calls_the_office_once_more_and_tells_the_answer(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "office_retry_after_s", 0)
    h, _ = await _to_no_answer(tmp_path)
    first = h.office()
    assert await h.turn("haan") == ["P_RETRY_SET", "P_ANYTHING_ELSE"]
    assert h.case.details["retry"]["state"] in ("scheduled", "calling")
    await _settle()
    oc = _newest_office_call(first)
    assert oc.state == "RINGING" and h.case.details["retry"]["state"] == "calling"
    m = len(h.events)
    await oc.answer()
    await oc.on_text("Is consumer number par koi bakaya nahi hai")
    await _settle()
    await oc.on_text("Reference nahi hai")
    await _settle()
    assert h.says(m)[:2] == ["P_RETRY_INTRO", "P_VERDICT_FAKE"]
    assert h.case.details["retry"] == {**h.case.details["retry"], "state": "done", "answer": "no"}
    assert any("says no unpaid bill" in s for s in h.sms)


async def test_retry_happens_once_even_if_the_office_still_doesnt_answer(tmp_path, monkeypatch):
    from app.outcall.hear import Heard
    monkeypatch.setattr(settings, "office_retry_after_s", 0)
    h, _ = await _to_no_answer(tmp_path)
    first = h.office()
    await h.turn("haan")
    await _settle()
    oc = _newest_office_call(first)
    m = len(h.events)
    await oc.finish(Heard(answer="no_answer"), reason="no_answer", say_bye=False)
    await _settle()
    assert h.says(m) == ["P_RETRY_INTRO", "P_NO_ANSWER"]
    assert h.flow.state != "RETRY_CONSENT" and len(OFFICE_CALLS) == 2


async def test_a_person_who_hung_up_gets_no_retry_they_never_agreed_to(tmp_path):
    from app.outcall.hear import Heard
    h = Help(tmp_path)
    called_back: list[str] = []

    async def call_back(to, text):
        called_back.append(text)

    h.flow.call_back = call_back
    await h.flow.start()
    await h.turn("Bijli katne ka message aaya hai MSEDCL ke naam se, aaj raat 9:30 baje connection kat jayega")
    await h.turn("Consumer number 1700 1234 5678 hai")
    await h.turn("Kartik")
    await h.turn("haan kar do")
    await h.flow.person_left()
    await h.office().finish(Heard(answer="no_answer"), reason="no_answer", say_bye=False)
    await _settle()
    assert "retry" not in h.case.details and len(OFFICE_CALLS) == 1
    assert len(called_back) == 1 and "1912" in called_back[0]


async def test_a_retry_is_only_for_the_plan_she_agreed_to(tmp_path, monkeypatch):
    from app.help import cases as Cases
    h, _ = await _to_no_answer(tmp_path)
    await h.turn("haan")
    agreed = h.case.plan
    h.case.plan = Cases.Plan(**{**Cases.asdict(agreed), "office_name": "Someone else"})
    await h.flow.retry_office(agreed)
    assert h.case.details["retry"]["state"] == "cancelled" and len(OFFICE_CALLS) == 1


async def test_a_retry_the_dialer_refuses_is_reported_not_hidden(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "office_retry_after_s", 0)
    h, _ = await _to_no_answer(tmp_path)
    m = len(h.events)

    async def refuse(*a, **kw):
        return None, "daily_limit"

    h.flow.dial = refuse
    await h.turn("haan")
    await _settle()
    assert h.says(m)[-1] == "P_RETRY_FAILED" and "1912" in h.texts(m)[-1]
    assert h.case.details["retry"]["state"] == "failed" and h.case.details["retry"]["why"] == "daily_limit"


async def test_office_that_needs_the_account_holder_gets_nothing_secret(tmp_path):
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    await h.turn("I got an SMS from HDFC saying my account will be blocked today unless I update KYC")
    await h.turn("I don't know")
    await h.turn("Priya")
    await h.turn("yes")
    oc = h.office()
    await oc.answer()
    out = await h.office_says("Who is this? Are you a robot?")
    assert out == ["O_WHO"]
    out = await h.office_says("Please tell me the OTP sent to the registered mobile to verify")
    assert out == ["O_CANT_SHARE", "O_BYE"]
    assert oc.verdict["answer"] == "need_person"
    assert "P_VERDICT_PERSON" in h.says()
    spoken = " ".join(t["text"] for t in oc.transcript if t["who"] == "roko").lower()
    assert "otp is" not in spoken and oc.blocked == 0


async def test_known_scams_are_answered_without_a_call(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("TRAI se call aaya ki mera sim 2 ghante mein band ho jayega, number band ho jayega")
    assert out[:2] == ["P_KNOWN_SCAM", "P_SCAM_NEXT"]
    assert h.flow.office_call is None and h.case.verdict["known"] is True


async def test_unlisted_organisation_is_never_called(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("Ek message aaya hai, pata nahi asli hai ya nahi")
    assert out == ["P_ASK_SENDER"]
    out = await h.turn("Kisi Sharma Finance wale ka hai")
    assert out[:2] == ["P_NOT_LISTED", "P_SCAM_NEXT"] and h.flow.office_call is None   # a name: no second ask
    # every case adds to the list: the name is queued for checking, without filler or digits
    assert C.wanted()[0]["name"] == "sharma finance" and C.wanted()[0]["asks"] == 1
    assert C.wanted_name("SMS aaya tha, Sharma Finance 98765 43210 se") == "Sharma Finance"


async def test_wages_owed_are_chased_then_a_claim_is_drafted(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("Maine teen mahine kaam kiya, November ki salary 12,000 rupaye nahi di malik ne")
    assert out == ["W_ASK_EMPLOYER"] and h.case.situation == "owe_me"
    assert h.case.details["amount_inr"] == 12000 and h.case.details["month"] == "november"
    out = await h.turn("Sharma Construction")
    assert out == ["W_ASK_PHONE"]
    out = await h.turn("98765 43210")
    assert out == ["P_ASK_NAME"]
    out = await h.turn("Ramesh")
    assert out == ["W_PLAN"]
    assert "98765 43210" in h.texts()[-1] and "7" in h.texts()[-1]
    out = await h.turn("haan")
    assert out == ["P_CALLING"]
    oc = h.office()
    await oc.answer()
    assert "12,000" in oc.transcript[-1]["text"]
    out = await h.office_says("Haan haan, agle hafte de denge")
    assert out == ["O_BYE"] and oc.verdict["answer"] == "promised"
    assert "W_PROMISED" in h.says() and h.case.status == "chasing" and h.case.next_action_at
    # a week passes; the employer has not paid
    res = await followup.advance(h.case)
    oc2 = OFFICE_CALLS[res["ran"]]
    assert oc2.state == "RINGING"
    await oc2.answer()
    await oc2.on_text("Abhi paise nahi hai, nahi denge, dobara call mat karna")
    for _ in range(20):
        await asyncio.sleep(0.01)
    assert oc2.verdict["answer"] == "refused"
    assert h.case.claim_draft and "Code on Wages" in h.case.claim_draft and "Sharma Construction" in h.case.claim_draft
    assert "samadhan" in h.case.details["callback"]["text"].lower()


async def test_threat_brings_in_family(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("CBI officer video call pe hai, bol raha hai digital arrest hai, jail bhejega")
    assert out == ["P_KNOWN_SCAM", "T_SAFETY"] and h.case.situation == "threatened"
    out = await h.turn("haan abhi bhi call pe hai")
    assert out == ["T_HANG_UP", "T_ASK_FAMILY"]
    out = await h.turn("Meri behen ko bulao, 98123 12345")
    assert out == ["P_ASK_NAME"]
    out = await h.turn("Sunita")
    assert out == ["T_PLAN"]
    out = await h.turn("haan")
    oc = h.office()
    await oc.answer()
    assert oc.transcript[0]["key"] == "O_INTRO_FAMILY"
    assert "पुलिस" in oc.transcript[1]["text"]
    out = await h.office_says("Haan main abhi usko call karti hoon")
    assert oc.verdict["answer"] == "yes" and "T_COMING" in h.says()


async def test_dialer_never_calls_emergency_or_unchecked_numbers(tmp_path, monkeypatch):
    C.init(DB(tmp_path / "d.db"))
    case = C.new_case(None, "hi", None)
    p = C.Plan(purpose="family", qkind="family", office_id=None, office_name="x", number_display="112", dial="112")
    oc, why = await dialer.place(case, p, on_event=None, on_done=None)
    assert oc is None and why == "emergency_line"
    monkeypatch.setattr(settings, "outcall_mode", "live")
    case.details["live"] = "all"
    best = C.Plan(purpose="verify", qkind="pending_dues", office_id="best_mumbai", office_name="BEST",
                  number_display="1800 227 550", dial="+911800227550")
    oc, why = await dialer.place(case, best, on_event=None, on_done=None)
    assert oc is None and why == "not_dialable"
    ms = C.Plan(purpose="verify", qkind="pending_dues", office_id="msedcl", office_name="MSEDCL",
                number_display="1912", dial="1912")
    oc, why = await dialer.place(case, ms, on_event=None, on_done=None)
    assert oc is None and why == "needs_indian_carrier"


def test_live_calls_need_a_trusted_session(tmp_path, monkeypatch):
    """Live mode on the server isn't enough: a plain browser visitor, a scripted demo and a judge's
    second phone all stay on the demo leg; a call into Roko's number reaches only the directory."""
    C.init(DB(tmp_path / "t.db"))
    case = C.new_case(None, "en", None)
    assert not C.calls_live(case)                       # demo mode
    monkeypatch.setattr(settings, "outcall_mode", "live")
    assert not C.calls_live(case)                       # untrusted browser visitor
    case.details["live"] = "offices"                    # rang Roko's number
    assert C.calls_live(case, office=True) and not C.calls_live(case, office=False)
    case.details["live"] = "all"                        # Call me after a code, or the judge code
    assert C.calls_live(case, office=False)
    case.details["scripted"] = True
    assert not C.calls_live(case)
    case.details.pop("scripted")
    case.details["demo_office_phone"] = "+919812300000"
    assert not C.calls_live(case)
    case.details.pop("demo_office_phone")
    case.details["office_browser"] = True
    assert not C.calls_live(case) and dialer.demo_target("fraud", case) is None


async def test_untrusted_visitor_never_dials_a_given_number(tmp_path, monkeypatch):
    C.init(DB(tmp_path / "u.db"))
    monkeypatch.setattr(settings, "outcall_mode", "live")
    rang = []

    async def fake_call(oc, to):
        rang.append(to)
    monkeypatch.setattr(dialer, "twilio_call", fake_call)
    case = C.new_case(None, "hi", None)
    p = C.Plan(purpose="wages", qkind="wages", office_id=None, office_name="Sharma Construction",
               number_display="98765 43210", dial="9876543210")
    oc, why = await dialer.place(case, p, on_event=None, on_done=None)
    assert rang == [] and oc is not None and oc.leg == "browser"


@pytest.mark.parametrize("line,ok", [
    ("Hello. I'm Roko, an AI assistant, calling on behalf of Kartik.", True),
    ("We will pay the fine today.", False),
    ("Kartik will transfer the money now.", False),
    ("His OTP is 482917.", False),
    ("Sorry, I can't share an OTP, PIN or identity details.", True),
    ("Yes, Kartik agrees to the settlement.", False),
    ("हम अभी भुगतान कर देंगे।", False),
    ("Is there any unpaid bill on consumer number 170012345678?", True),
    ("Is there any unpaid bill on consumer number 999912345678?", False),
])
def test_outgoing_line_check(line, ok):
    assert check_line(line, {"170012345678"}).ok is ok


@pytest.mark.parametrize("text,purpose,answer", [
    ("Koi bakaya nahi hai sir", "verify", "no"),
    ("Koi bill baaki nahi hai", "verify", "no"),            # the finale's own office line, double a
    ("Humne aisa koi SMS nahi bheja", "verify", "no"),
    ("We did not send that message", "verify", "no"),
    ("No, there is no KYC pending, we never send such links", "verify", "no"),
    ("Nothing outstanding on this account", "verify", "no"),
    ("Yes, KYC is pending on this account", "verify", "yes"),
    ("Haan, 2,340 baaki hai", "verify", "yes"),
    ("2,340 rupaye ka bill abhi tak bhara nahi hai", "verify", "yes"),
    ("Hum aise SMS nahi bhejte, fake hai", "verify", "no"),
    ("Account holder ko khud call karna padega", "verify", "need_person"),
    ("15 tarikh tak de denge", "wages", "promised"),
    ("Paise pehle hi de diye", "wages", "paid"),
    ("Nahi denge, kaam chhod ke gaya", "wages", "refused"),
    ("Haan main abhi call karta hoon", "family", "yes"),
    ("Abhi nahi kar sakta, bahar hoon", "family", "no"),
])
def test_office_replies_are_read_by_code(text, purpose, answer):
    from datetime import datetime
    from app.db import IST
    assert hear_rules(text, purpose, datetime(2026, 12, 13, 11, 0, tzinfo=IST)).answer == answer


def test_situations():
    assert parse("Bijli wale ka message aaya hai", expecting=None).situation == "is_this_real"
    assert parse("Mere SBI account se 48,000 kat gaye", expecting=None).situation == "money_gone"
    assert parse("Seth ne do mahine ki pagar nahi di", expecting=None).situation == "owe_me"
    assert parse("Koi police wala dhamki de raha hai", expecting=None).situation == "threatened"


async def test_the_number_in_the_message_is_flagged(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("MSEDCL ka message aaya, aaj raat bijli kat jayegi, officer ko 98765 12345 pe call karo")
    # The rules call it a scam (personal number, overnight cut-off), then offer proof from the office itself.
    assert out == ["P_CHECK_SCAM", "P_CHECK_CONFIRM", "P_ASK_FACT"]
    assert "निजी मोबाइल" in h.texts()[-3]
    assert h.case.details["message_number_official"] is False
    assert h.case.details["check"]["verdict"] == "scam"
    assert any(k == "flag" and p.get("kind") == "scam_number" for k, p in h.events)


def phone_legs(h, ok=True):
    """Pretend both calls are real phone calls that can be joined."""
    joined = []

    async def join_office(oc):
        joined.append(oc.id)
        return ok
    h.flow.can_join = lambda: True
    h.flow.join_office = join_office
    return joined


async def phone_office(h):
    oc = h.office()
    oc.leg, oc.twilio_sid = "phone", "CA" + "1" * 32
    await oc.answer()
    return oc


async def test_family_who_says_yes_is_joined_to_the_call(tmp_path):
    h = Help(tmp_path)
    joined = phone_legs(h)
    await h.flow.start()
    await h.turn("CBI officer video call pe hai, bol raha hai digital arrest hai, jail bhejega")
    await h.turn("haan abhi bhi call pe hai")
    await h.turn("Meri behen ko bulao, 98123 12345")
    await h.turn("Sunita")
    await h.turn("haan")
    oc = await phone_office(h)
    out = await h.office_says("Haan main abhi usko call karti hoon")
    assert out == ["O_CONNECTING"] and oc.verdict["join"] is True
    assert joined == [oc.id] and "T_JOINING" in h.says() and "T_COMING" not in h.says()
    assert any(k == "bridge" for k, _ in h.events) and h.flow.ended


async def test_office_that_needs_the_person_is_joined_to_them_not_told_secrets(tmp_path):
    h = Help(tmp_path, lang="en")
    joined = phone_legs(h)
    await h.flow.start()
    await h.turn("I got an SMS from HDFC saying my account will be blocked today unless I update KYC")
    await h.turn("I don't know")
    await h.turn("Priya")
    await h.turn("yes")
    oc = await phone_office(h)
    # A bank line: Roko listens first, and a person opening with an OTP ask gets the introduction, then a no.
    out = await h.office_says("Please tell me the OTP sent to the registered mobile to verify")
    assert out[-2:] == ["O_CANT_SHARE", "O_BRING_PERSON"] and out[0] == "O_INTRO" and joined == [oc.id]
    assert "P_JOIN_OFFICE" in h.says() and "OTP" in h.texts()[h.says().index("P_JOIN_OFFICE")]


async def test_when_joining_fails_the_person_still_gets_the_answer(tmp_path):
    h = Help(tmp_path)
    phone_legs(h, ok=False)
    await h.flow.start()
    await h.turn("CBI officer video call pe hai, bol raha hai digital arrest hai, jail bhejega")
    await h.turn("haan abhi bhi call pe hai")
    await h.turn("Meri behen ko bulao, 98123 12345")
    await h.turn("Sunita")
    await h.turn("haan")
    await phone_office(h)
    await h.office_says("Haan main abhi usko call karti hoon")
    assert "T_COMING" in h.says() and not h.flow.ended


async def test_browser_calls_are_never_joined(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    await h.turn("CBI officer video call pe hai, bol raha hai digital arrest hai, jail bhejega")
    await h.turn("haan abhi bhi call pe hai")
    await h.turn("Meri behen ko bulao, 98123 12345")
    await h.turn("Sunita")
    await h.turn("haan")
    oc = h.office()
    await oc.answer()
    out = await h.office_says("Haan main abhi usko call karti hoon")
    assert out == ["O_BYE"] and oc.verdict["join"] is False


async def test_asking_for_a_person_is_honest_about_who_answers(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("Mujhe kisi insaan se baat karni hai")
    assert out == ["P_HANDOFF_SAVED"] and h.flow.ended
    h2 = Help(tmp_path)
    sent = []

    async def transfer(summary):
        sent.append(summary)
        return True
    h2.flow.can_transfer, h2.flow.transfer = (lambda: True), transfer
    await h2.flow.start()
    await h2.turn("Bijli katne ka message aaya hai MSEDCL ke naam se")
    out = await h2.turn("Officer se baat karao")
    assert out == ["P_HANDOFF"] and "MSEDCL" in sent[0]


class FakePost:
    def __init__(self):
        self.sent = []

    async def post(self, url, data=None, auth=None, timeout=None):
        self.sent.append(data)

        class R:
            def raise_for_status(self):
                pass

            def json(self):
                return {"sid": "CA" + "2" * 32}
        return R()


async def threat_until_family_call(h):
    await h.flow.start()
    await h.turn("CBI officer video call pe hai, bol raha hai digital arrest hai, jail bhejega")
    await h.turn("haan abhi bhi call pe hai")
    await h.turn("Meri behen ko bulao, 98123 12345")
    await h.turn("Sunita")
    await h.turn("haan")
    return h.office()


async def test_voicemail_on_a_family_call_ends_it_with_no_message(tmp_path, monkeypatch):
    from app.config import settings
    from app.outcall import dialer
    fake = FakePost()
    monkeypatch.setattr(dialer, "client", lambda: fake)
    monkeypatch.setattr(settings, "public_base_url", "https://roko.test")
    h = Help(tmp_path)
    oc = await threat_until_family_call(h)
    await dialer.twilio_call(oc, "+919000000002")
    assert fake.sent[-1]["MachineDetection"] == "Enable" and fake.sent[-1]["AsyncAmd"] == "true"
    assert "/twilio/office-amd?oc=" + oc.id in fake.sent[-1]["AsyncAmdStatusCallback"]
    hung = []

    async def hangup():
        hung.append(True)
    oc.hangup_leg = hangup
    await oc.answer()
    await oc.machine_answered()
    await asyncio.sleep(0.05)          # the help flow hears the verdict in its own task
    assert oc.verdict["answer"] == "no_answer" and oc.verdict["reason"] == "voicemail" and hung
    assert any("Voicemail picked up" in t["text"] for t in h.case.timeline)
    assert "T_NOT_REACHED" in h.says()


async def test_offices_get_no_machine_detection_and_answers_are_kept(tmp_path, monkeypatch):
    from app.config import settings
    from app.outcall import dialer
    fake = FakePost()
    monkeypatch.setattr(dialer, "client", lambda: fake)
    monkeypatch.setattr(settings, "public_base_url", "https://roko.test")
    h = Help(tmp_path)
    await h.flow.start()
    await h.turn("MSEDCL ka message aaya, aaj raat bijli kat jayegi")
    await h.turn("Consumer number 1700 1234 5678")
    await h.turn("Kamala")
    await h.turn("haan")
    oc = h.office()
    await dialer.twilio_call(oc, "+919000000003")
    assert "MachineDetection" not in fake.sent[-1]             # office IVRs would read as machines
    # a person who already answered keeps the answer even if detection says "machine" late
    h2 = Help(tmp_path)
    oc2 = await threat_until_family_call(h2)
    await oc2.answer()
    await h2.office_says("Haan main abhi usko call karti hoon")
    await oc2.machine_answered()
    assert oc2.verdict["answer"] == "yes"



async def test_follow_ups_to_an_employer_stop_after_two(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    c = h.case
    from app.help.cases import Plan
    c.plan = Plan(purpose="wages", qkind="wages", office_id=None, office_name="Sharma Construction", number_display="98••• ••210",
                  dial="+919876543210", source="caller", checked=None, first_name="Ramesh", facts={}, question_en="",
                  question_hi="", question_local="", person_lang="hi")
    c.ladder_step = followup.MAX_FOLLOWUPS + 1
    assert await followup.run_next(c) is None
    assert "Follow-ups used up" in c.timeline[-1]["text"]


async def test_without_an_anthropic_key_gemini_reads_people_and_offices(monkeypatch):
    from datetime import datetime
    from app.help import understand as U
    from app.nlu import gemini
    from app.outcall import hear as H
    seen = []

    async def fake_generate(model, parts, schema, timeout, system=None):
        seen.append((model, "situation" in schema["properties"]))
        if "situation" in schema["properties"]:
            return {"situation": "is_this_real", "organisation": "MSEDCL", "yes_no": "none", "gloss_en": "power cut SMS",
                    "_usage": {}}
        return {"answer": "no", "act": "none", "language": "hi", "gloss_en": "no dues", "_usage": {}}
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    monkeypatch.setattr(settings, "gemini_api_key", "x")
    monkeypatch.setattr(gemini, "generate_json", fake_generate)
    said = await U.understand("bijli wale ka message aaya, kat jayegi", expecting=None)
    assert said.source == "gemini" and said.situation == "is_this_real"
    heard = await H.hear("koi bakaya nahi hai", "verify", "Is any bill unpaid?", datetime.now())
    assert heard.answer == "no" and seen == [(settings.nlu_fallback_model, True), (settings.nlu_fallback_model, False)]
    # an OTP never leaves the server, whichever model is set
    otp = await U.understand("mera OTP 482913 hai", expecting=None)
    assert otp.source != "gemini" and len(seen) == 2


# --- Off-script: what a mentor says when they don't follow the script (scripts/offscript.py runs the long version)

async def test_who_are_you_is_answered_then_the_question_comes_back(tmp_path):
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    for q in ("Who is this?", "Are you a bot?", "What can you do?"):
        out = await h.turn(q)
        assert out[0] == "P_ABOUT" and len(out) == 2, (q, out)
    hi = Help(tmp_path / "hi")
    await hi.flow.start()
    assert (await hi.turn("Kaun bol raha hai?"))[0] == "P_ABOUT"
    assert (await hi.turn("Aap bot ho kya?"))[0] == "P_ABOUT"


async def test_mumbling_gets_examples_before_any_goodbye(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    assert await h.turn("hmm") == ["P_WHAT"]
    assert await h.turn("haan") == ["P_EXAMPLES"]
    assert await h.turn("kya?") == ["P_UNCLEAR"]
    out = await h.turn("MSEDCL ka message aaya bijli katne ka")
    assert out and out[0] in ("P_ASK_FACT", "P_ASK_NAME") and not h.flow.ended


async def test_prize_that_wants_money_first_is_a_scam_without_a_call(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("KBC se call aaya, 25 lakh ki lottery jeeti hai, pehle 5000 processing fee bhejo")
    assert out[:2] == ["P_CHECK_SCAM", "P_SCAM_NEXT"] and h.flow.office_call is None
    assert h.case.verdict["answer"] == "no" and "pay_first" in h.case.verdict["rules"]   # a rule, said as one


async def test_courier_drugs_and_police_is_a_threat_not_a_call_to_112(tmp_path):
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    out = await h.turn("FedEx called, they say my parcel has drugs and police will come")
    assert "T_SAFETY" in out and "P_UNVERIFIED" not in out and h.flow.office_call is None


async def test_after_a_verdict_one_unclear_line_is_not_a_hang_up(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    await h.turn("KBC lottery jeeti hai, pehle fee bhejo")
    assert await h.turn("Achha par mera beta bhi pooch raha tha") == ["P_AFTER_HELP"]
    assert await h.turn("theek hai, dhanyavad") == ["P_GOODBYE"]


async def test_marathi_dont_know_and_ho(tmp_path):
    from app.help.understand import parse
    assert parse("माहित नाही", expecting="fact").unknown
    said = parse("हो", expecting="name")
    assert not said.name


# ---------- ask the real person (13 Dec) ----------

async def test_family_in_trouble_message_offers_to_ask_the_real_person(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("Mummy, accident ho gaya, 50,000 bhejo is number pe 98765 43210")
    assert "P_CHECK_SCAM" in out and out[-1] == "K_OFFER" and h.flow.state == "K_FAMILY"
    # the number from the message is never used
    out = await h.turn("mera beta hai, 98765 43210")
    assert out == ["K_NOT_THAT_NUMBER"] and not h.case.details.get("family_phone")
    out = await h.turn("98123 12345")
    assert out == ["P_ASK_NAME"]
    out = await h.turn("Sunita")
    assert out == ["K_PLAN"] and h.case.plan.qkind == "family_check" and h.case.plan.dial.endswith("9812312345")
    await h.turn("haan")
    oc = h.office()
    await oc.answer()
    assert oc.transcript[0]["key"] == "O_INTRO_FAMILY"
    await h.office_says("No, I'm fine, I didn't send anything")
    assert oc.verdict["answer"] == "no" and "K_SAFE" in h.says() and "T_ASK_FAMILY" not in h.says()


async def test_family_check_in_english_who_then_number(tmp_path):
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    out = await h.turn("I got a message: Papa I met with an accident, I'm in hospital, send 30000 urgently")
    assert out[-1] == "K_OFFER"
    assert await h.turn("yes please") == ["K_ASK_WHO"]
    out = await h.turn("my son")
    assert out == ["K_ASK_NUMBER"]
    assert await h.turn("98123 12345") == ["P_ASK_NAME"]
    await h.turn("Ramesh")
    await h.turn("yes")
    oc = h.office()
    await oc.answer()
    await h.office_says("Yes, I sent it, I need the money")
    assert oc.verdict["answer"] == "yes" and "K_SENT" in h.says()


async def test_family_check_declined_gives_the_safe_habit(tmp_path):
    h = Help(tmp_path, lang="en")
    await h.flow.start()
    await h.turn("Mom, I'm at the police station, send 20000 now")
    assert await h.turn("no") == ["K_DECLINED", "P_ANYTHING_ELSE"]


def test_family_check_hearing():
    from datetime import datetime
    now = datetime(2026, 12, 13, 10, 0)
    assert hear_rules("No, I'm fine", "family_check", now).answer == "no"
    assert hear_rules("nahi maine koi message nahi bheja", "family_check", now).answer == "no"
    assert hear_rules("haan maine bheja tha", "family_check", now).answer == "yes"


async def test_with_the_bank_on_the_laptop_the_family_member_is_on_the_laptop_too(tmp_path, monkeypatch):
    C.init(DB(tmp_path / "f.db"))
    case = C.new_case(None, "hi", None)
    case.details.update({"live": "all", "office_browser": True})
    monkeypatch.setattr(settings, "outcall_mode", "live")
    assert not C.calls_live(case, office=False) and dialer.demo_target("family", case) is None
    # a second phone given for Call me plays the bank and the family member alike
    case.details.pop("office_browser")
    case.details["demo_office_phone"] = "+919812312345"
    assert not C.calls_live(case, office=False)     # the dialer then rings demo_office_phone (needs Twilio keys)

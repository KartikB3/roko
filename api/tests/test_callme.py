"""'Call me': Roko rings the person's phone. Twilio is faked; no real call is placed."""
import base64
import hashlib
import hmac
import uuid

import pytest
from fastapi.testclient import TestClient

from app import http, twilio
from app.config import settings
from app.main import _indian_mobile, app


class FakeTwilio:
    def __init__(self):
        self.calls = []

    async def post(self, url, data=None, auth=None, timeout=None):
        self.calls.append(data)
        self.urls = getattr(self, "urls", []) + [url]
        if url.endswith("/VerificationCheck"):
            return Resp({"status": "approved" if data.get("Code") == "123456" else "pending"})
        if url.endswith("/Services"):
            return Resp({"sid": "VA" + "0" * 32})
        if url.endswith("/Verifications"):
            return Resp({"status": "pending", "channel": data.get("Channel")})
        return Resp({"sid": "CA" + "0" * 32})

    balance = "20.00"

    async def get(self, url, params=None, auth=None, timeout=None):
        if url.endswith("/Balance.json"):
            return Resp({"balance": self.balance, "currency": "USD"})
        return Resp({"services": []})


class Resp:
    status_code = 200

    def __init__(self, j):
        self.j = j

    def raise_for_status(self):
        pass

    def json(self):
        return self.j


@pytest.fixture
def phone_line(monkeypatch):
    fake = FakeTwilio()
    monkeypatch.setattr(settings, "twilio_account_sid", "ACtest")
    monkeypatch.setattr(settings, "twilio_auth_token", "secret")
    monkeypatch.setattr(settings, "twilio_number", "+15550001111")
    monkeypatch.setattr(settings, "public_base_url", "https://roko.test")
    monkeypatch.setattr(settings, "google_tts_api_key", "x")
    monkeypatch.setattr(settings, "judge_code", "finale")
    monkeypatch.setattr(settings, "console_passcode", "staff-only")
    from app import phonebudget
    monkeypatch.setattr(phonebudget, "_balance", (0.0, None))       # read the fake balance afresh
    monkeypatch.setattr(http, "client", lambda: fake)

    async def no_prewarm(*a, **k):   # startup would fetch voice clips with the fake key
        return None
    from app.speech import tts
    monkeypatch.setattr(tts, "prewarm", no_prewarm)
    return fake


def fresh() -> str:
    """A new mobile each run: the per-number daily limit lives in the server's database."""
    return "9" + str(uuid.uuid4().int)[:9]


def body(**kw):
    return {"phone": fresh(), "code": "finale", "visitor_id": str(uuid.uuid4()), **kw}


@pytest.mark.parametrize("raw,want", [
    ("9876543210", "+919876543210"), ("+91 98765 43210", "+919876543210"), ("098765-43210", "+919876543210"),
    ("1930", None), ("112", None), ("1800 233 3435", None), ("5876543210", None), ("+1 415 555 0100", None),
])
def test_only_indian_mobiles(raw, want):
    assert _indian_mobile(raw) == want


def test_no_phone_line_without_twilio():
    with TestClient(app) as c:
        r = c.post("/api/callme", json=body())
        assert r.status_code == 400 and r.json()["error"] == "no_phone_line"


def test_call_me_rings_the_person_with_a_stream_to_the_help_line(phone_line):
    with TestClient(app) as c:
        assert c.post("/api/callme", json=body(code="wrong")).json()["error"] == "code_wrong"
        assert c.post("/api/callme", json=body(phone="112")).json()["error"] == "bad_number"
        same = fresh()
        # a judge may play the office on their own phone (the office call arrives by call waiting)
        assert "ref" in c.post("/api/callme", json=body(phone=same, office_phone=same)).json()
        me, office = fresh(), fresh()
        r = c.post("/api/callme", json=body(phone=me, office_phone=office)).json()
        ref = r["ref"]
        sent = phone_line.calls[-1]
        assert sent["To"] == "+91" + me and sent["From"] == "+15550001111"
        assert "wss://roko.test/twilio/stream" in sent["Twiml"] and ref in sent["StatusCallback"]
        token = next(t for t, (_, who, extra) in twilio._tokens.items() if extra.get("ref") == ref)
        assert twilio._tokens[token][2]["office_phone"] == "+91" + office
        # the status needs the token
        assert c.get(f"/api/callme/{ref}").status_code in (401, 403)
        st = c.get(f"/api/callme/{ref}", params={"token": r["token"]}).json()
        assert st["status"] == "ringing" and st["call_id"] is None


def test_status_webhook_is_signed_and_updates_the_status(phone_line):
    with TestClient(app) as c:
        ref = c.post("/api/callme", json=body()).json()["ref"]
        url = f"https://roko.test/twilio/callme-status?ref={ref}"
        form = {"CallStatus": "no-answer", "CallSid": "CA1"}
        assert c.post(f"/twilio/callme-status?ref={ref}", data=form).status_code == 403
        data = url + "".join(k + form[k] for k in sorted(form))
        sig = base64.b64encode(hmac.new(b"secret", data.encode(), hashlib.sha1).digest()).decode()
        assert c.post(f"/twilio/callme-status?ref={ref}", data=form,
                      headers={"X-Twilio-Signature": sig}).status_code == 204
        assert twilio.CALLME[ref]["status"] == "no-answer"


def test_a_number_gets_only_a_few_calls_a_day(phone_line, monkeypatch):
    monkeypatch.setattr(settings, "calls_per_number_per_day", 1)
    with TestClient(app) as c:
        phone = "70000" + str(uuid.uuid4().int)[:5]
        codes = [c.post("/api/callme", json=body(phone=phone)).status_code for _ in range(4)]
        assert codes == [200, 200, 200, 429]   # judges get three times the limit


def test_the_second_phone_plays_the_office(phone_line, monkeypatch):
    from types import SimpleNamespace
    from app.outcall import dialer
    monkeypatch.setattr(settings, "office_test_number", "+919111111111")
    assert dialer.demo_target("verify", SimpleNamespace(details={"demo_office_phone": "+919000054321"})) == "+919000054321"
    assert dialer.demo_target("verify", SimpleNamespace(details={})) == "+919111111111"


def test_the_big_screen_watches_a_call_with_its_token():
    with TestClient(app) as c:
        r = c.post("/api/calls", json={"mode": "text", "flow": "help", "visitor_id": str(uuid.uuid4())}).json()
        with c.websocket_connect(r["ws_path"]) as ws:
            assert ws.receive_json()["type"] == "call_started"
            with c.websocket_connect(f"/ws/watch/{r['call_id']}?token=wrong") as bad:
                assert bad.receive_json()["type"] == "error"
            with c.websocket_connect(f"/ws/watch/{r['call_id']}?token={r['token']}") as watch:
                seen = [watch.receive_json() for _ in range(2)]
                assert seen[0]["type"] == "call_started"
                ws.send_json({"type": "utterance", "text": "MSEDCL ka message aaya, officer ko 98765 12345 pe call karo"})
                got = []
                while not any(e.get("type") == "flag" for e in got):
                    got.append(watch.receive_json())
                assert got[-1]["kind"] == "scam_number"
            ws.send_json({"type": "hangup"})


async def test_joining_moves_both_calls_into_one_room(phone_line):
    from app import bridge
    assert await bridge.join("roko-oc-1", ["CAperson", "CAoffice"])
    assert [u.rsplit("/", 1)[-1] for u in phone_line.urls[-2:]] == ["CAperson.json", "CAoffice.json"]
    assert all("<Conference" in d["Twiml"] and "roko-oc-1" in d["Twiml"] for d in phone_line.calls[-2:])
    assert not await bridge.join("roko-oc-2", ["CAperson", ""])


async def test_hand_over_rings_the_person_on_duty_who_hears_the_summary_first(phone_line, monkeypatch):
    from app import bridge
    assert not await bridge.transfer("CAperson", "summary", "hi")     # no HANDOFF_NUMBER: nobody to ring
    monkeypatch.setattr(settings, "handoff_number", "112")
    assert not await bridge.transfer("CAperson", "summary", "hi")     # never an emergency line
    monkeypatch.setattr(settings, "handoff_number", "+919000011111")
    assert await bridge.transfer("CAperson", "UPI fraud, Rs 20,000 from SBI", "hi")
    twiml = phone_line.calls[-1]["Twiml"]
    assert "+919000011111" in twiml and 'callerId="+15550001111"' in twiml and "/twilio/whisper?w=" in twiml
    wid = twiml.split("whisper?w=")[1].split('"')[0]
    with TestClient(app) as c:
        url = f"https://roko.test/twilio/whisper?w={wid}"
        data = url
        sig = base64.b64encode(hmac.new(b"secret", data.encode(), hashlib.sha1).digest()).decode()
        r = c.post(f"/twilio/whisper?w={wid}", headers={"X-Twilio-Signature": sig})
        assert r.status_code == 200 and "Rs 20,000 from SBI" in r.text
        assert c.post(f"/twilio/whisper?w={wid}").status_code == 403


async def test_a_phone_session_joins_and_hands_over_through_twilio(phone_line, monkeypatch):
    from types import SimpleNamespace
    from app import session as S
    with TestClient(app):
        sess = S.CallSession(call_id="ph-join-test", channel="phone", msisdn="+919000000001", audio_format="ulaw8k",
                             flow_kind="help")
        assert not sess.flow.can_join()                      # no Twilio call id yet
        sess.call_sid = "CAperson"
        assert sess.flow.can_join() and not sess.flow.can_transfer()
        oc = SimpleNamespace(id="oc-x", leg="phone", twilio_sid="CAoffice", speaking=False)
        assert await sess.flow.join_office(oc)
        assert [u.rsplit("/", 1)[-1] for u in phone_line.urls[-2:]] == ["CAperson.json", "CAoffice.json"]
        assert not await sess.flow.join_office(SimpleNamespace(id="oc-y", leg="browser", twilio_sid=None, speaking=False))
        monkeypatch.setattr(settings, "handoff_number", "+919000011111")
        assert sess.flow.can_transfer() and await sess.flow.transfer("summary")
        web = S.CallSession(call_id="web-join-test", channel="web", msisdn="+919812345678", flow_kind="help")
        web.call_sid = "CAweb"
        assert not web.flow.can_join() and not web.flow.can_transfer()



def test_without_the_judge_code_the_phone_owner_proves_it_first(phone_line):
    from app import verify
    with TestClient(app) as c:
        me = fresh()
        b = {"phone": me, "visitor_id": str(uuid.uuid4())}
        assert c.post("/api/callme", json=b).json()["error"] == "otp_needed"
        assert c.post("/api/callme", json={**b, "office_phone": fresh(), "otp": "123456"}).json()["error"] == "judges_only"
        sent = c.post("/api/callme/code", json={"phone": me}).json()
        assert sent == {"sent": True, "channel": "call"}                 # a voice call by default
        assert phone_line.calls[-1]["To"] == "+91" + me and phone_line.calls[-1]["Channel"] == "call"
        assert c.post("/api/callme/code", json={"phone": me, "channel": "sms"}).json()["channel"] == "sms"
        assert c.post("/api/callme", json={**b, "otp": "000000"}).json()["error"] == "otp_wrong"
        r = c.post("/api/callme", json={**b, "otp": "123456"}).json()
        assert r["ref"].startswith("cm-") and phone_line.calls[-1]["To"] == "+91" + me
        assert verify.APPROVED["+91" + me] > 0                          # a second call needs no new code
        # codes are limited per number per day
        assert c.post("/api/callme/code", json={"phone": me}).status_code == 200
        assert c.post("/api/callme/code", json={"phone": me}).status_code == 429
        assert c.post("/api/callme/code", json={"phone": "112"}).json()["error"] == "bad_number"



# ---------- fixed quotas: nothing can run up the Twilio bill ----------

def signed(url, form):
    data = url + "".join(k + form[k] for k in sorted(form))
    return base64.b64encode(hmac.new(b"secret", data.encode(), hashlib.sha1).digest()).decode()


def test_every_call_has_a_twilio_time_limit_and_its_worst_case_is_reserved(phone_line):
    from app import phonebudget
    with TestClient(app) as c:
        before = phonebudget.today()
        c.post("/api/callme", json=body())
        sent = phone_line.calls[-1]
        assert int(sent["TimeLimit"]) == settings.max_call_seconds + 60      # Twilio ends it, whatever happens here
        after = phonebudget.today()
        assert after["calls"] == before["calls"] + 1
        assert round(after["reserved"] - before["reserved"], 4) == phonebudget.worst_case("callme") == 0.42


def test_the_daily_cap_refuses_a_call_that_could_go_over(phone_line, monkeypatch):
    from app import phonebudget
    with TestClient(app) as c:
        t = phonebudget.today()
        monkeypatch.setattr(settings, "twilio_daily_cap_usd", t["spent"] + t["reserved"] + 0.6)
        r1 = c.post("/api/callme", json=body()).json()
        assert r1.get("ref")
        r2 = c.post("/api/callme", json=body())
        assert r2.status_code == 429 and r2.json()["error"] == "daily_cap"     # 0.42 + 0.42 > 0.6: never dialled
        n = len(phone_line.calls)
        # the first call ends after 65 s: it costs 2 started minutes (0.12), and the rest is freed
        url = f"https://roko.test/twilio/callme-status?ref={r1['ref']}"
        form = {"CallStatus": "completed", "CallDuration": "65", "CallSid": "CA1"}
        c.post(f"/twilio/callme-status?ref={r1['ref']}", data=form, headers={"X-Twilio-Signature": signed(url, form)})
        assert c.post("/api/callme", json=body()).status_code == 200 and len(phone_line.calls) == n + 1


def test_a_low_balance_or_too_many_calls_stops_dialling(phone_line, monkeypatch):
    from app import phonebudget
    with TestClient(app) as c:
        phone_line.balance = "3.20"                          # floor is 3: a 0.42 call would go under it
        r = c.post("/api/callme", json=body())
        assert r.status_code == 429 and r.json()["error"] == "balance_floor"
        phone_line.balance = "20.00"
        monkeypatch.setattr(phonebudget, "_balance", (0.0, None))
        monkeypatch.setattr(settings, "twilio_calls_per_day", phonebudget.today()["calls"])
        r = c.post("/api/callme", json=body())
        assert r.status_code == 429 and r.json()["error"] == "call_count"
        r = c.post("/api/callme/code", json={"phone": fresh()})
        assert r.status_code == 429 and r.json()["error"] == "call_count"   # one-time codes count too


async def test_office_and_call_back_calls_are_limited_too(phone_line, monkeypatch):
    from app import phonebudget
    from app.outcall import dialer
    monkeypatch.setattr(dialer, "client", lambda: phone_line)
    with TestClient(app):
        await dialer.twilio_say_call("+919000000009", "test", "hi")
        assert phone_line.calls[-1]["TimeLimit"] == "90"
        monkeypatch.setattr(settings, "twilio_daily_cap_usd", 0)
        n = len(phone_line.calls)
        await dialer.twilio_say_call("+919000000009", "test", "hi")          # over the cap: silently not placed
        assert len(phone_line.calls) == n
        assert phonebudget.limit_s("office") == settings.office_call_seconds + 30


def test_shield_rings_you_to_be_merged_into_the_suspicious_call(phone_line):
    """Shield over the phone: the same guarded Call me, with a listening flow on the stream."""
    import json as _json
    with TestClient(app) as c:
        me = fresh()
        r = c.post("/api/callme", json=body(phone=me, shield=True, name="Kamala", language="en")).json()
        token = next(t for t, (_, who, extra) in twilio._tokens.items() if extra.get("ref") == r["ref"])
        extra = twilio._tokens[token][2]
        assert extra["shield"] is True and extra["name"] == "Kamala"
        assert phone_line.calls[-1]["TimeLimit"]                       # the same Twilio time limit
        with c.websocket_connect("/twilio/stream") as ws:
            ws.send_text(_json.dumps({"event": "start", "start": {"streamSid": "MZ1", "callSid": "CAshield1",
                                      "customParameters": {"token": token, "from": "+91" + me}}}))
            from app import session as S
            import time as _t
            for _ in range(50):
                sess = S.SESSIONS.get("ph-" + "CAshield1"[-10:])
                if sess:
                    break
                _t.sleep(0.02)
            assert sess is not None and sess.kind == "shield" and sess.flow.name == "Kamala"
            ws.send_text(_json.dumps({"event": "stop"}))


def test_key_tones_swap_the_office_stream_without_ending_the_call(phone_line):
    """Pressing a key in a phone menu: Twilio plays the tone, then a new stream resumes the same call."""
    import json as _json
    from app.help import cases as C
    from app.outcall.office import OfficeCall
    with TestClient(app) as c:
        case = C.new_case("ivr-test", "en", "+919812345678")
        plan = C.Plan(purpose="verify", qkind="kyc_general", office_id="sbi", office_name="State Bank of India",
                      number_display="080 2659 9990", dial="+918026599990", question_en="does SBI send KYC links?",
                      question_hi="क्या SBI KYC लिंक भेजता है?", person_lang="en", menu=True)
        oc = OfficeCall(case, plan)
        oc.twilio_sid = "CAivr"
        with c.websocket_connect("/twilio/office-stream") as ws:
            ws.send_text(_json.dumps({"event": "start", "start": {"streamSid": "MZa", "customParameters": {"oc": oc.id, "token": oc.token()}}}))
            import time as _t
            for _ in range(50):
                if oc.state == "MENU":
                    break
                _t.sleep(0.02)
            assert oc.state == "MENU" and oc.leg == "phone"
            oc.reconnecting = True                     # what dialer.send_digits sets before Twilio swaps the stream
            ws.send_text(_json.dumps({"event": "stop"}))
        _t.sleep(0.1)
        assert not oc.ended                            # the old stream closing didn't end the call
        with c.websocket_connect("/twilio/office-stream") as ws2:
            ws2.send_text(_json.dumps({"event": "start", "start": {"streamSid": "MZb", "customParameters":
                                       {"oc": oc.id, "token": oc.token(), "resume": "1"}}}))
            for _ in range(50):
                if not oc.reconnecting:
                    break
                _t.sleep(0.02)
            assert not oc.reconnecting and oc.state == "MENU" and not oc.ended
            ws2.send_text(_json.dumps({"event": "stop"}))
        _t.sleep(0.1)
        assert oc.ended                                # a stop that isn't a key swap is the line going down


async def test_send_digits_redirects_the_call_with_tones_then_the_stream(phone_line, monkeypatch):
    from app.help import cases as C
    from app.outcall import dialer
    from app.outcall.office import OfficeCall
    monkeypatch.setattr(dialer, "client", lambda: phone_line)      # dialer holds its own reference to the client
    with TestClient(app):
        case = C.new_case("ivr-test2", "en", "+919812345678")
        plan = C.Plan(purpose="verify", qkind="kyc_general", office_id="sbi", office_name="SBI", number_display="x", dial="x", menu=True)
        oc = OfficeCall(case, plan)
        oc.twilio_sid = "CAivr2"
        await dialer.send_digits(oc, "1")
        sent = phone_line.calls[-1]
        assert phone_line.urls[-1].endswith("/Calls/CAivr2.json")
        assert '<Play digits="w1"/>' in sent["Twiml"] and 'name="resume" value="1"' in sent["Twiml"] and oc.reconnecting

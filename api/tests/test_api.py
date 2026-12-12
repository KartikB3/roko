"""The API with no keys: health, a typed browser call end to end, the console feed, export."""
from fastapi.testclient import TestClient

from app.main import app


def collect_until(ws, stop_type: str, limit: int = 200) -> list[dict]:
    out = []
    for _ in range(limit):
        evt = ws.receive_json()
        out.append(evt)
        if evt["type"] == stop_type:
            break
    return out


def says_until_question(ws) -> list[dict]:
    """Read events until Roko asks something (a say followed by the server going quiet)."""
    return collect_until(ws, "say")


def test_health_without_keys():
    with TestClient(app) as c:
        h = c.get("/api/health").json()
        assert h["ok"] and h["mode"] == "no-key"
        assert "GEMINI_API_KEY" in h["keys_missing"]
        assert h["providers"]["stt"]["chain"] == ["browser (Web Speech API)"]


def test_typed_call_is_filed_and_console_sees_it():
    with TestClient(app) as c:
        r = c.post("/api/calls", json={"mode": "text", "visitor_id": "pytest"}).json()
        assert r["ok"] and r["stt"] == "text" and r["tts"] == "browser"
        with c.websocket_connect("/ws/console") as console:
            snap = console.receive_json()
            assert snap["type"] == "snapshot"
            with c.websocket_connect(r["ws_path"]) as ws:
                first = collect_until(ws, "say")
                assert first[0]["type"] == "call_started" and first[-1]["key"] == "GREET"
                assert first[-1]["browser_voice"] is True
                ws.send_json({"type": "utterance", "text": "Mere SBI account se 48,000 kat gaye aadha ghanta pehle"})
                evs = []
                while not any(e.get("key") == "SAFETY_Q" for e in evs):
                    evs.append(ws.receive_json())
                assert [e["key"] for e in evs if e["type"] == "say"] == ["REASSURE", "SAFETY_Q"]
                ws.send_json({"type": "utterance", "text": "nahi"})
                evs = []
                while not any(e.get("key") == "BANK_MATCH" for e in evs):
                    evs.append(ws.receive_json())
                assert any(e["type"] == "match" and e.get("status") == "found" for e in evs)
                ws.send_json({"type": "utterance", "text": "haan wahi hai"})
                evs = []
                while not any(e.get("key") == "SUMMARY_CONSENT" for e in evs):
                    evs.append(ws.receive_json())
                ws.send_json({"type": "utterance", "text": "haan kar dijiye"})
                evs = collect_until(ws, "call_ended")
                ticket = [e for e in evs if e["type"] == "ticket" and e.get("ack_no")][0]
                assert evs[-1]["reason"] == "filed"
                call_id = evs[-1]["call_id"]
            seen = [console.receive_json() for _ in range(5)]
            assert all(e["call_id"] == call_id for e in seen)
        export = c.get(f"/api/calls/{call_id}/export")
        assert export.status_code == 200 and export.json()["complaint"]["ack_no"] == ticket["ack_no"]
        listing = c.get("/api/calls").json()["calls"]
        assert any(x["call_id"] == call_id and x["end_reason"] == "filed" for x in listing)
        replay = c.get(f"/api/calls/{call_id}/replay").json()
        assert replay["events"][0]["type"] == "call_started"


def test_otp_never_reaches_transcript():
    with TestClient(app) as c:
        r = c.post("/api/calls", json={"mode": "text"}).json()
        with c.websocket_connect(r["ws_path"]) as ws:
            collect_until(ws, "say")
            ws.send_json({"type": "utterance", "text": "OTP hai 4 8 2 9 1 7"})
            evs = collect_until(ws, "say")
            cap = [e for e in evs if e["type"] == "caption"][0]
            assert cap["redacted"] and not any(ch.isdigit() for ch in cap["text"])
            assert evs[-1]["key"] == "STOP_SENSITIVE"
            ws.send_json({"type": "hangup"})


def test_expired_call_id_is_rejected():
    with TestClient(app) as c:
        with c.websocket_connect("/ws/call/web-nope") as ws:
            assert ws.receive_json()["type"] == "error"


def test_caller_number_is_masked_everywhere():
    from app.models import Complaint, mask_msisdn
    c = Complaint(call_id="x", caller_msisdn="+919812345678")
    c.callback_number.value = "+919812345678"
    pub = c.public()
    assert pub["caller_msisdn"] == "+91••••••5678" and pub["callback_number"]["value"] == "+91••••••5678"
    assert mask_msisdn("+919812345678").endswith("5678")


def test_replay_retiming_plays_lines_in_sequence():
    from app.session import retime
    evs = [{"type": "say", "t": 1.0, "dur": 3.0}, {"type": "say", "t": 1.01, "dur": 2.0},
           {"type": "state", "t": 1.02}, {"type": "caption", "t": 7.5}, {"type": "say", "t": 8.6, "dur": 1.0}]
    out = retime(evs)
    assert [e["t"] for e in out] == [1.0, 4.0, 4.0, 7.5, 8.6]


def test_console_and_records_need_the_passcode_once_set(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "console_passcode", "letmein")
    with TestClient(app) as c:
        assert c.get("/api/health").json()["console_locked"] is True
        r = c.post("/api/calls", json={"mode": "text"}).json()
        call_id, token = r["call_id"], r["token"]
        with c.websocket_connect(r["ws_path"]) as ws:
            collect_until(ws, "say")
            ws.send_json({"type": "hangup"})
        assert c.get("/api/calls").status_code == 401
        assert c.get("/api/calls", headers={"x-roko-code": "letmein"}).status_code == 200
        assert c.get(f"/api/calls/{call_id}/export").status_code == 401
        assert c.get(f"/api/calls/{call_id}/export?token={token}").status_code == 200
        assert c.get(f"/api/calls/{call_id}/export?token=wrong").status_code == 401
        assert c.post(f"/api/calls/{call_id}/takeover?token={token}").status_code == 401
        with c.websocket_connect("/ws/console") as console:
            assert console.receive_json()["type"] == "error"
        with c.websocket_connect("/ws/console?code=letmein") as console:
            assert console.receive_json()["type"] == "snapshot"


def test_judge_code_lifts_the_visitor_limit_but_not_the_spend_cap(monkeypatch):
    from app import main
    from app.config import settings
    monkeypatch.setattr(settings, "judge_code", "finale")
    monkeypatch.setattr(settings, "calls_per_visitor_per_day", 1)
    import uuid
    a, b = "judge-a-" + uuid.uuid4().hex[:6], "judge-b-" + uuid.uuid4().hex[:6]
    ip = f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.9"
    with TestClient(app):
        g = main.guard
        assert g.check(ip, a, paid=True) == (True, None)
        g.record(ip, a)
        assert g.check(ip, a, paid=True)[0] is False
        assert g.check(ip, b, paid=True)[0] is True     # same venue IP, other browser
        assert g.check(ip, a, paid=True, judge=True)[0] is True
        monkeypatch.setattr(settings, "daily_spend_cap_usd", 0.0)
        assert g.check(ip, a, paid=True, judge=True) == (False, "daily_spend_cap")


def test_help_call_rings_the_office_page_and_brings_back_the_answer():
    """The v2 demo through the real API: a typed help call, the plan, consent, the office
    page joining with the signed link, and the verdict arriving back in the person's call."""
    with TestClient(app) as c:
        r = c.post("/api/calls", json={"mode": "text", "flow": "help"}).json()
        with c.websocket_connect(r["ws_path"]) as ws:
            first = collect_until(ws, "say")
            assert first[-1]["key"] == "P_GREET"
            ws.send_json({"type": "utterance", "text": "MSEDCL ka message aaya hai ki aaj raat bijli kat jayegi"})
            collect_until(ws, "say")
            ws.send_json({"type": "utterance", "text": "pata nahi"})
            collect_until(ws, "say")
            ws.send_json({"type": "utterance", "text": "Kartik"})
            evs = []
            while not any(e.get("key") == "P_PLAN_DEMO" for e in evs):
                evs.append(ws.receive_json())
            case_evt = [e for e in evs if e["type"] == "case"][-1]
            case_id, case_token = case_evt["case"]["id"], case_evt["token"]
            ws.send_json({"type": "utterance", "text": "haan"})
            evs = []
            while not any(e.get("key") == "P_CALLING" for e in evs):
                evs.append(ws.receive_json())
            ring = [e for e in evs if e["type"] == "office" and e["kind"] == "office_ring"][0]
            oc_id, join = ring["office_call_id"], ring["join"]
            token = join.split("token=")[1]
            with c.websocket_connect(f"/ws/office/{oc_id}?token=wrong") as bad:
                assert bad.receive_json()["type"] == "error"
            with c.websocket_connect(f"/ws/office/{oc_id}?token={token}") as office:
                assert office.receive_json()["type"] == "office_call"
                office.send_json({"type": "answer"})
                said = []
                while len([e for e in said if e["type"] == "office_say"]) < 2:
                    said.append(office.receive_json())
                assert "AI" in said[[e["type"] for e in said].index("office_say")]["text"]
                office.send_json({"type": "utterance", "text": "Nahi, MSEDCL personal number se aise message nahi bhejta, fake hai"})
                while not any(e["type"] == "office_say" and e.get("key") == "O_REF_ASK" for e in said):
                    said.append(office.receive_json())
                office.send_json({"type": "utterance", "text": "Reference number nahi hai"})
                while not any(e["type"] == "office_verdict" for e in said):
                    said.append(office.receive_json())
            evs = []
            while not any(e.get("key") == "P_ANYTHING_ELSE" for e in evs):
                evs.append(ws.receive_json())
            assert "P_VERDICT_FAKE" in [e.get("key") for e in evs]
            ws.send_json({"type": "hangup"})
        got = c.get(f"/api/cases/{case_id}?token={case_token}").json()["case"]
        assert got["verdict"]["answer"] == "no" and got["plan"]["dial"] is None
        assert c.get(f"/api/cases/{case_id}").status_code in (200, 401)
        d = c.get("/api/directory").json()
        assert any(e["id"] == "msedcl" and e["status"] == "checked" for e in d["entries"])


def test_replays_never_carry_signed_tokens():
    from app.access import scrub
    e = scrub({"type": "case", "case": {"id": "c1"}, "token": "abc", "join": "/office?id=x&token=y"})
    assert "token" not in e and e["join"] is None and e["case"] == {"id": "c1"}
    import pathlib
    for f in pathlib.Path(__file__).resolve().parents[2].joinpath("web/public/replays").glob("*/replay.json"):
        text = f.read_text(encoding="utf-8")
        assert '"token"' not in text and "token=" not in text, f


def test_demo_pay_puts_a_simulated_payment_in_the_ledger():
    with TestClient(app) as c:
        r = c.post("/api/demo-pay", json={"amount_inr": 4999, "bank": "HDFC", "to": "kyc.update@okaxis"}).json()
        assert r["simulated"] and r["debit"]["amount_inr"] == 4999 and r["from"].endswith("5678")
        assert c.post("/api/demo-pay", json={"amount_inr": 10, "bank": "NOPE"}).status_code == 400
        assert c.post("/api/demo-pay", json={"amount_inr": 10, "to": "drop table"}).status_code == 400
        assert c.post("/api/demo-pay", json={"amount_inr": 10, "phone": "112"}).status_code == 400


def test_the_console_passcode_is_masked_in_the_access_log():
    import logging
    from app.main import _MaskPasscode
    rec = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                            ("1.2.3.4:5", "GET", "/api/office/ringing?code=secret1&x=1", "1.1", 200), None)
    _MaskPasscode().filter(rec)
    assert "secret1" not in rec.getMessage() and "code=***&x=1" in rec.getMessage()

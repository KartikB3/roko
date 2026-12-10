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
    with TestClient(app):
        g = main.guard
        assert g.check("10.0.0.1", "judge-a", paid=True) == (True, None)
        g.record("10.0.0.1", "judge-a")
        assert g.check("10.0.0.1", "judge-a", paid=True)[0] is False
        assert g.check("10.0.0.1", "judge-b", paid=True)[0] is True     # same venue IP, other browser
        assert g.check("10.0.0.1", "judge-a", paid=True, judge=True)[0] is True
        monkeypatch.setattr(settings, "daily_spend_cap_usd", 0.0)
        assert g.check("10.0.0.1", "judge-a", paid=True, judge=True) == (False, "daily_spend_cap")

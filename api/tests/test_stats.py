"""/proof counts: totals and failures from real records, nothing personal."""
import json

from fastapi.testclient import TestClient

from app import stats
from app.db import DB
from app.help import cases as C
from app.main import app


def test_reply_time_runs_from_speech_end_to_voice_ready():
    ev = [{"type": "caption", "who": "caller", "t": 10.0}, {"type": "latency", "stt_ms": 400},
          {"type": "say", "t": 10.9}, {"type": "say", "t": 14.0},
          {"type": "caption", "who": "caller", "t": 20.0, "unclear": True}, {"type": "say", "t": 21.0}]
    assert [round(x) for x in stats.reply_times(ev)] == [1300]


def test_counts_and_failures_without_personal_details(tmp_path):
    db = DB(tmp_path / "s.db")
    C.init(db)
    db.call_started("ph-1", "phone", "hi", None)
    db.add_event("ph-1", {"seq": 0, "type": "caption", "who": "caller", "t": 1.0, "text": "Sunita 98123 12345"})
    db.add_event("ph-1", {"seq": 1, "type": "latency", "t": 1.0, "stt_ms": 500})
    db.add_event("ph-1", {"seq": 2, "type": "say", "t": 2.0, "text": "..."})
    c = C.new_case("ph-1", "hi", "+919812345678")
    c.situation = "threatened"
    c.details["first_name"] = "Sunita"
    c.calls = [
        {"id": "oc-1", "leg": "phone", "purpose": "verify", "office": "MSEDCL (Mahavitaran)", "blocked": 1,
         "transcript": [{"who": "roko", "text": "..."}, {"who": "office", "text": "koi bakaya nahi"}],
         "verdict": {"answer": "no", "at": "2026-12-11T10:00"}},
        {"id": "oc-2", "leg": "phone", "purpose": "family", "office": "sister", "transcript": [],
         "verdict": {"answer": "no_answer", "at": "2026-12-11T10:05", "reason": "hung_up"}},
    ]
    c.log("Joined the person and the family member in one call; Roko stepped out")
    C.save(c)
    s = stats.compute(db)
    assert s["calls"]["phone"] == 1 and s["calls"]["help"] == 1
    assert s["office"]["placed"] == 2 and s["office"]["answered"] == 1 and s["office"]["usable"] == 1
    assert s["office"]["blocked_lines"] == 1 and s["office"]["joined"] == 1
    assert s["reply_ms"]["phone_median"] == 1500
    assert s["failures"][0]["what"] == "Call to family member: no answer"
    dump = json.dumps(s)
    assert "Sunita" not in dump and "98123" not in dump and "9812345678" not in dump and "sister" not in dump
    assert stats.compute(db, "2099-01-01")["calls"]["total"] == 0


def test_stats_endpoint_is_public_and_checks_its_date():
    with TestClient(app) as c:
        assert c.get("/api/stats").status_code == 200
        assert c.get("/api/stats?since=yesterday").status_code == 400

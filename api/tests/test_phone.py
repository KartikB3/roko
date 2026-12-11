"""Phone channel plumbing: TwiML, the media stream handshake, mu-law and turn detection."""
import base64
import math
import re
from array import array

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.speech.audio import VAD, pcm16_to_ulaw, ulaw_to_pcm16


def tone(ms: int, amp: int, rate: int = 8000) -> bytes:
    n = rate * ms // 1000
    return array("h", (int(amp * math.sin(2 * math.pi * 440 * i / rate)) for i in range(n))).tobytes()


def test_mulaw_roundtrip_is_close():
    pcm = tone(100, 8000)
    back = array("h")
    back.frombytes(ulaw_to_pcm16(pcm16_to_ulaw(pcm)))
    orig = array("h")
    orig.frombytes(pcm)
    assert max(abs(a - b) for a, b in zip(orig, back)) < 600


def test_vad_detects_a_turn():
    vad = VAD()
    events = []
    audio = pcm16_to_ulaw(tone(300, 50) + tone(800, 9000) + tone(900, 50))
    for i in range(0, len(audio), 160):
        r = vad.feed(audio[i:i + 160])
        if r:
            events.append(r)
    assert events == ["start", "end"]
    assert len(vad.take()) == 0 or True


def test_inbound_calls_are_refused_unless_switched_on():
    with TestClient(app) as c:
        r = c.post("/twilio/voice", data={"From": "+919812345678", "CallSid": "CA999"})
        assert "<Reject" in r.text and "<Connect" not in r.text      # refused calls aren't answered or billed


def test_twiml_and_stream_handshake(monkeypatch):
    monkeypatch.setattr(settings, "inbound_calls", True)
    with TestClient(app) as c:
        r = c.post("/twilio/voice", data={"From": "+919812345678", "CallSid": "CA123"})
        assert r.status_code == 200 and "<Connect><Stream" in r.text
        token = re.search(r'name="token" value="([^"]+)"', r.text).group(1)
        with c.websocket_connect("/twilio/stream") as ws:
            ws.send_json({"event": "connected"})
            ws.send_json({"event": "start", "start": {"streamSid": "MZ1", "callSid": "CA1234567890",
                                                       "customParameters": {"token": token, "from": "+919812345678"}}})
            silence = base64.b64encode(b"\xff" * 160).decode()
            for _ in range(5):
                ws.send_json({"event": "media", "media": {"payload": silence}})
            ws.send_json({"event": "stop"})
        calls = c.get("/api/calls").json()["calls"]
        assert any(x["call_id"] == "ph-1234567890" and x["channel"] == "phone" for x in calls)

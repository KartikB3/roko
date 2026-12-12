"""A whole phone call over the Twilio Media Streams protocol, with speech-to-text and the
voice replaced by fakes: turn detection on real 8 kHz mu-law frames, marks, playback
tracking, the call flow, filing, and the stream closing after the goodbye."""
import asyncio
import base64
import json
import math
import re
import socket
import threading
import time
from array import array

import httpx
import pytest
import uvicorn
import websockets

from app.config import settings
from app.speech import stt, tts
from app.speech.audio import pcm16_to_ulaw
from app.speech.stt import Transcript

LINES = ["Mere SBI account se 48,000 kat gaye aadha ghanta pehle", "Nahi", "Haan wahi hai", "Haan kar dijiye"]


def frames(ms: int, amp: int) -> list[str]:
    n = 8 * ms
    pcm = array("h", (int(amp * math.sin(2 * math.pi * 300 * i / 8000)) for i in range(n))).tobytes()
    ulaw = pcm16_to_ulaw(pcm)
    return [base64.b64encode(ulaw[i:i + 160]).decode() for i in range(0, len(ulaw), 160)]


@pytest.fixture()
def server(monkeypatch):
    heard = iter(LINES)

    async def fake_tts(text, lang, fmt="mp3", slow=False):
        return b"\xff" * 400, 0.0, "fake-voice"

    async def fake_stt(audio, mime="audio/wav", rate=16000, lang_hint="hi"):
        return Transcript(next(heard, ""), "hi", 0.95, "fake-stt", 5, 0.0)

    monkeypatch.setattr(settings, "google_tts_api_key", "test-only")
    monkeypatch.setattr(settings, "inbound_calls", True)
    monkeypatch.setattr(settings, "money_gone_flow", "practice")   # this test covers the report flow
    monkeypatch.setattr(tts, "synthesize", fake_tts)
    monkeypatch.setattr(stt, "transcribe", fake_stt)
    monkeypatch.setattr(tts, "prewarm", lambda *a, **k: asyncio.sleep(0))
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    from app.main import app
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"127.0.0.1:{port}"
    srv.should_exit = True
    th.join(timeout=5)


def test_phone_call_is_filed_over_media_streams(server):
    async def run() -> list[str]:
        twiml = httpx.post(f"http://{server}/twilio/voice", data={"From": "+919812345678", "CallSid": "CAe2e"}).text
        token = re.search(r'name="token" value="([^"]+)"', twiml).group(1)
        said: list[str] = []
        async with websockets.connect(f"ws://{server}/twilio/stream") as ws:
            await ws.send(json.dumps({"event": "start", "start": {"streamSid": "MZ1", "callSid": "CA00000e2e01",
                                                                   "customParameters": {"token": token}}}))
            closed = False

            async def drain(quiet_s: float) -> None:
                nonlocal closed
                while True:
                    try:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=quiet_s))
                    except asyncio.TimeoutError:
                        return
                    except websockets.ConnectionClosed:
                        closed = True
                        return
                    if msg["event"] == "mark":        # Twilio echoes a mark once the audio has played
                        said.append(msg["mark"]["name"])
                        await ws.send(json.dumps({"event": "mark", "mark": msg["mark"]}))

            await drain(1.0)
            for _ in LINES:
                for f in frames(600, 9000) + frames(900, 30):   # a short sentence, then quiet
                    await ws.send(json.dumps({"event": "media", "media": {"payload": f}}))
                await drain(1.5)
            await drain(4.0)
            assert closed, "the stream should close after the goodbye has played"
        return said

    said = asyncio.run(run())
    assert len(said) >= 10
    calls = httpx.get(f"http://{server}/api/calls").json()["calls"]
    call = [c for c in calls if c["call_id"] == "ph-00000e2e01"][0]
    assert call["end_reason"] == "filed" and call["ack_no"]

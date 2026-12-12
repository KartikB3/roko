"""WhatsApp: a forwarded message, screenshot or voice note in; the verdict and a voice note out."""
import base64
import hashlib
import hmac
import time

import pytest
from fastapi.testclient import TestClient

from app import whatsapp
from app.check import live
from app.config import settings
from app.main import app


async def _none(*a, **k):
    return None


@pytest.fixture
def wa(monkeypatch):
    monkeypatch.setattr(settings, "twilio_account_sid", "ACtest")
    monkeypatch.setattr(settings, "twilio_auth_token", "secret")
    monkeypatch.setattr(settings, "public_base_url", "https://roko.test")
    monkeypatch.setattr(settings, "google_tts_api_key", "")
    monkeypatch.setattr(live, "registered", _none)
    monkeypatch.setattr(live, "web_risk", _none)
    sent = []

    async def fake_send(to, from_, body, media_url=None):
        sent.append({"to": to, "from": from_, "body": body, "media": media_url})
    monkeypatch.setattr(whatsapp, "send", fake_send)
    whatsapp._hits.clear()
    return sent


def signed(form):
    url = "https://roko.test/twilio/whatsapp"
    data = url + "".join(k + form[k] for k in sorted(form))
    return base64.b64encode(hmac.new(b"secret", data.encode(), hashlib.sha1).digest()).decode()


def post(c, form):
    return c.post("/twilio/whatsapp", data=form, headers={"X-Twilio-Signature": signed(form)})


def wait(sent, n=1):
    for _ in range(100):
        if len(sent) >= n:
            return
        time.sleep(0.02)


def test_unsigned_webhooks_are_refused(wa):
    with TestClient(app) as c:
        assert c.post("/twilio/whatsapp", data={"From": "whatsapp:+919812345678", "Body": "hi"}).status_code == 403


def test_a_forwarded_scam_gets_the_verdict_with_reasons(wa):
    form = {"From": "whatsapp:+919812345678", "To": "whatsapp:+14155238886", "NumMedia": "0",
            "Body": "Dear customer your SBI YONO will be blocked today. Update KYC at http://sbi-yono-kyc.top/upd"}
    with TestClient(app) as c:
        r = post(c, form)
        assert r.status_code == 200 and "<Response/>" in r.text           # answered at once
        wait(wa)
    m = wa[-1]
    assert m["to"] == "whatsapp:+919812345678" and m["from"] == "whatsapp:+14155238886"
    assert m["body"].startswith("🚩 SCAM") and "State Bank of India" in m["body"] and "OTP" in m["body"]


def test_hello_gets_the_welcome_in_the_senders_language(wa):
    with TestClient(app) as c:
        post(c, {"From": "whatsapp:+919800000001", "To": "whatsapp:+14155238886", "NumMedia": "0", "Body": "नमस्ते"})
        wait(wa)
    assert "रोको" in wa[-1]["body"]


def test_a_voice_note_is_heard_then_checked(wa, monkeypatch):
    from app.speech import stt

    async def fake_media(url):
        assert whatsapp._twilio_media_url(url)
        return b"OggS fake opus", "audio/ogg"

    async def fake_tr(audio, mime, lang):
        return stt.Transcript("Madam main CBI se bol raha hoon, aap digital arrest mein ho, video call pe raho", "hi", 0.9, "test", 0, 0.0)
    monkeypatch.setattr(whatsapp, "_fetch_media", fake_media)
    monkeypatch.setattr(whatsapp, "_transcribe", fake_tr)
    form = {"From": "whatsapp:+919800000002", "To": "whatsapp:+14155238886", "NumMedia": "1", "Body": "",
            "MediaUrl0": "https://api.twilio.com/2010-04-01/Accounts/ACtest/Messages/MM1/Media/ME1",
            "MediaContentType0": "audio/ogg"}
    with TestClient(app) as c:
        post(c, form)
        wait(wa)
    body = wa[-1]["body"]
    assert body.startswith("🚩 SCAM") and "मैंने सुना" in body and "CBI" in body


def test_media_only_from_twilio_and_a_sender_limit(wa, monkeypatch):
    assert not whatsapp._twilio_media_url("https://evil.example/x.jpg")
    assert not whatsapp._twilio_media_url("http://api.twilio.com/x")
    assert whatsapp._twilio_media_url("https://api.twilio.com/2010-04-01/Accounts/AC/Messages/MM/Media/ME")
    monkeypatch.setattr(settings, "whatsapp_per_hour", 2)
    with TestClient(app) as c:
        for i in range(3):
            post(c, {"From": "whatsapp:+919800000003", "To": "whatsapp:+14155238886", "NumMedia": "0",
                     "Body": f"Earn Rs 5000 daily liking YouTube videos task {i}"})
        wait(wa, 3)
    assert "a lot of checks" in wa[-1]["body"]


def test_voice_note_reply_is_served_once_made():
    whatsapp.MEDIA["tok123"] = (time.time() + 60, b"ID3mp3", "audio/mpeg")
    with TestClient(app) as c:
        r = c.get("/media/tok123.mp3")
        assert r.status_code == 200 and r.content == b"ID3mp3"
        assert c.get("/media/nope.mp3").status_code == 404

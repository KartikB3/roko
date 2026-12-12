"""Shield: Roko on a live call speaks up when the caller follows a scam script."""
import asyncio

import pytest

from app.shield import ShieldFlow
from app.shield.detect import cues


@pytest.mark.parametrize("window,latest,cue", [
    ("Madam aapke phone pe ek OTP aaya hoga, woh bata dijiye", "Madam aapke phone pe ek OTP aaya hoga, woh bata dijiye", "otp"),
    ("This is CBI. You are under digital arrest.", "This is CBI. You are under digital arrest.", "digital_arrest"),
    ("Mumbai police here. Do not disconnect, stay on the video call.", "stay on the video call.", "digital_arrest"),
    ("Your account is frozen. Transfer the money to the RBI safe account for verification",
     "Transfer the money to the RBI safe account for verification", "safe_account"),
    ("Download AnyDesk and tell me the code", "Download AnyDesk and tell me the code", "remote_app"),
    ("Kisi ko mat batana, ghar walon ko bhi nahi", "Kisi ko mat batana", "secrecy"),
    ("Your FedEx parcel has drugs and passports", "Your FedEx parcel has drugs and passports", "courier_drugs"),
    ("Pay the settlement amount to the police to close the case", "Pay the settlement amount", "fine"),
    ("Buy Google Play cards worth 10000 and send the codes", "send the codes", "gift_card"),
    ("ನಿಮ್ಮ ಫೋನಿಗೆ ಬಂದ OTP ಹೇಳಿ", "ನಿಮ್ಮ ಫೋನಿಗೆ ಬಂದ OTP ಹೇಳಿ", "otp"),
    ("మీ ఫోన్‌కి వచ్చిన OTP చెప్పండి", "మీ ఫోన్‌కి వచ్చిన OTP చెప్పండి", "otp"),
])
def test_scam_scripts_are_heard(window, latest, cue):
    assert cue in {c.id for c in cues(window, latest) if c.red}


@pytest.mark.parametrize("talk", [
    "Hello beta, khana kha liya?",
    "Your order will reach by 6 pm, please keep the cash ready",
    "Sir I am calling from HDFC about your credit card offer, are you interested?",
    "Do not share your OTP with anyone, sir, the bank never asks for it",
    "Main kal aaunga, ghar pe rehna",
])
def test_ordinary_calls_stay_quiet(talk):
    assert not [c for c in cues(talk, talk) if c.red]


class Rec:
    def __init__(self):
        self.events = []

    async def __call__(self, kind, payload):
        self.events.append((kind, payload))

    def says(self):
        return [p["key"] for k, p in self.events if k == "say"]


async def test_shield_joins_warns_once_and_stops_a_secret():
    rec = Rec()
    f = ShieldFlow(rec, "hi", name="Kamala")
    await f.start()
    assert rec.says() == ["SHIELD_JOIN_NAMED"] and "Kamala" in rec.events[-1][1]["text"]
    await f.on_heard("Namaste madam, main SBI se bol raha hoon")
    assert rec.says() == ["SHIELD_JOIN_NAMED"]                     # nothing wrong yet: Roko stays quiet
    await f.on_heard("Aapka account block ho jayega aaj")
    assert rec.says() == ["SHIELD_JOIN_NAMED"]                     # amber: screen only
    await f.on_heard("Aapke phone pe OTP aaya hoga, bata dijiye")
    assert rec.says()[-2:] == ["SHIELD_W_otp", "SHIELD_HANGUP_NAMED"]
    await f.on_heard("OTP bata dijiye jaldi")                        # same cue again: no second lecture
    assert rec.says().count("SHIELD_W_otp") == 1
    await f.on_heard("4 8 2 9 1 3", sensitive="otp")                 # she starts reading it out
    assert rec.says()[-1] == "SHIELD_STOP_SECRET"
    await f.end("hung_up")
    end = [p for k, p in rec.events if k == "shield_end"][0]
    assert end["verdict"] == "scam" and "OTP" in end["complaint_text"] and "4 8 2 9" not in end["complaint_text"]
    assert "Call 1930" in end["where_to_report"]


async def test_shield_session_over_the_browser():
    """The whole thing as a browser session: speakerphone next to the laptop."""
    from fastapi.testclient import TestClient
    from app import session as S
    from app.main import app
    sent = []

    async def send(evt):
        sent.append(evt)
    with TestClient(app):
        pass                                     # runs startup: the session module gets its database
    sess = S.CallSession(call_id="web-shieldtest", channel="web", language="en", visitor="v-1", send=send,
                         flow_kind="shield", shield_name="Ravi", stt_mode="text", tts_mode="browser")
    await sess.start()
    await sess.on_text("Hello sir, this is Mumbai police cyber cell. Your parcel has drugs.")
    await sess.on_text("You are under digital arrest. Do not disconnect.")
    kinds = [e.get("type") or e.get("kind") for e in sent]
    texts = [e.get("text", "") for e in sent if (e.get("type") or e.get("kind")) == "say"]
    assert any("parcel" in t.lower() or "digital" in t.lower() or "arrest" in t.lower() for t in texts)
    assert any("Ravi" in t and "hang up" in t for t in texts)
    await sess.hangup()
    assert any((e.get("type") or e.get("kind")) == "shield_end" for e in sent)

"""Scripted calls through the real call flow, rule-based understanding and the simulated
bank and ticket systems: no keys, no network."""
from datetime import datetime

import pytest

from app.flow import IST, CallFlow, apply_correction, spoken_digits, spoken_upi
from app.govclient import GovClient
from app.models import Complaint
from app.nlu import rules


class Call:
    def __init__(self, msisdn: str = "+919812345678", language: str = "hi"):
        self.events: list[tuple[str, dict]] = []
        self.now = datetime.now(IST).replace(second=0, microsecond=0)
        self.c = Complaint(call_id="test-call-0001", channel="web", language=language, caller_msisdn=msisdn)
        self.flow = CallFlow(self.c, GovClient(""), self.emit, now=lambda: self.now)

    async def emit(self, kind: str, payload: dict) -> None:
        self.events.append((kind, payload))

    def mark(self) -> int:
        return len(self.events)

    def says(self, since: int = 0) -> list[str]:
        return [p["key"] for k, p in self.events[since:] if k == "say"]

    def texts(self, since: int = 0) -> list[str]:
        return [p["text"] for k, p in self.events[since:] if k == "say"]

    def of(self, kind: str) -> list[dict]:
        return [p for k, p in self.events if k == kind]

    async def turn(self, text: str) -> list[str]:
        m = self.mark()
        kind = rules.sensitive(text)
        nlu = rules.parse(text, expecting=self.flow.expecting_for_nlu(), now=self.now)
        if kind:
            nlu.sensitive = kind
        await self.flow.on_utterance(text, nlu)
        return self.says(m)


async def test_hinglish_main_call_bank_match_and_filing():
    call = Call()
    await call.flow.start()
    assert call.says() == ["GREET"]
    out = await call.turn("Bank wala ban ke call aaya, OTP le liya, mere SBI account se 48,000 kat gaye, aadha ghanta pehle.")
    assert out == ["REASSURE", "SAFETY_Q"]
    assert call.c.amount_inr.value == 48000 and call.c.bank.value == "SBI" and call.c.fraud_time.status == "heard"
    out = await call.turn("Nahi, ab koi call nahi aa raha.")
    assert out == ["LOOKUP", "BANK_MATCH"]
    assert "48,000" in call.texts()[-1] and "refund.help@ybl" in call.texts()[-1]
    out = await call.turn("Haan, wahi hai.")
    assert out == ["SUMMARY_CONSENT"]
    assert call.c.transaction_ids.status == "confirmed" and call.c.scammer_upi_id.value == "refund.help@ybl"
    reg = call.of("registry")
    assert reg and reg[0]["reports_last_hour"] >= 2
    out = await call.turn("Haan, kar dijiye.")
    assert out == ["FILING", "ACK", "NEXT_STEPS", "GOODBYE"]
    ticket = [t for t in call.of("ticket") if t.get("ack_no")][0]
    assert len(ticket["ack_no"]) == 12 and ticket["status"] == "lien_requested"
    assert call.of("sms") and ticket["ack_no"][:4] in call.of("sms")[0]["body"].replace(" ", "")
    assert call.of("call_ended")[0]["reason"] == "filed"
    assert all(call.c.slot(f).status == "confirmed" for f in ("amount_inr", "fraud_time", "bank"))
    assert call.c.consent_at


async def test_english_call_asks_only_for_missing_details():
    call = Call(language="hi")
    await call.flow.start()
    out = await call.turn("Someone called pretending to be from my bank and I lost fifty thousand rupees.")
    assert out == ["REASSURE", "SAFETY_Q"] and call.c.language == "en"
    assert (await call.turn("No.")) == ["ASK_fraud_time"]
    assert (await call.turn("About twenty minutes ago.")) == ["ASK_bank"]
    assert (await call.turn("HDFC Bank.")) == ["LOOKUP", "BANK_MATCH"]
    assert (await call.turn("Yes, that's it.")) == ["SUMMARY_CONSENT"]
    assert (await call.turn("Yes please.")) == ["FILING", "ACK", "NEXT_STEPS", "GOODBYE"]
    assert call.c.amount_inr.value == 50000 and call.c.bank.value == "HDFC"
    assert call.texts()[-3].startswith("Your complaint is filed")


async def test_marathi_call_replies_in_marathi():
    call = Call()
    await call.flow.start()
    out = await call.turn("माझ्या स्टेट बँक खात्यातून 25,000 रुपये गेले, दहा मिनिटांपूर्वी.")
    assert out == ["REASSURE", "SAFETY_Q"] and call.c.language == "mr"
    assert "कोणी अजूनही" in call.texts()[-1]
    assert (await call.turn("नाही, आता कोणी फोन करत नाही.")) == ["LOOKUP", "BANK_MATCH"]
    assert "वाजता" in call.texts()[-1]
    assert (await call.turn("होय, बरोबर आहे.")) == ["SUMMARY_CONSENT"]
    assert (await call.turn("होय, नोंदवा.")) == ["FILING", "ACK", "NEXT_STEPS", "GOODBYE"]
    assert call.texts()[-3].startswith("तक्रार नोंदवली")


async def test_no_bank_match_falls_back_to_utr_readback_with_correction():
    call = Call(msisdn="+919800000099")
    await call.flow.start()
    await call.turn("मेरे SBI खाते से 12,000 रुपये कट गए, दस मिनट पहले.")
    out = await call.turn("नहीं.")
    assert out == ["LOOKUP", "NO_MATCH", "ASK_transaction_ids"]
    out = await call.turn("चार एक दो सात आठ नौ शून्य तीन दो पांच छह एक")
    assert out == ["READBACK_digits"] and "412, 789, 032, 561" in call.texts()[-1]
    out = await call.turn("नहीं, आखिरी 7 है")
    assert out == ["READBACK_digits"] and "412, 789, 032, 567" in call.texts()[-1]
    out = await call.turn("हाँ, सही है")
    assert out == ["SUMMARY_CONSENT"]
    assert call.c.transaction_ids.value == "412789032567" and call.c.transaction_ids.status == "confirmed"
    out = await call.turn("हाँ")
    # the caller's word alone files the complaint, but no hold: the bank never confirmed the payment
    assert out[:3] == ["FILING", "ACK", "ACK_NO_HOLD"]
    assert call.of("ticket")[-1]["status"] == "registered"


async def test_wrong_length_utr_twice_is_saved_unverified_and_filing_continues():
    call = Call(msisdn="+919800000099")
    await call.flow.start()
    await call.turn("मेरे SBI खाते से 12,000 रुपये कट गए, दस मिनट पहले.")
    await call.turn("नहीं.")
    out = await call.turn("4127 8903 256")
    assert out == ["INVALID_transaction_ids", "KEYPAD"] and "11" in call.texts()[-2]
    out = await call.turn("4127 8903 251")
    assert out[0] == "MOVE_ON"
    assert call.c.transaction_ids.status == "unverified"
    assert out[-1] == "SUMMARY_CONSENT"


async def test_otp_read_out_is_stopped_and_question_repeated():
    call = Call()
    await call.flow.start()
    await call.turn("Mere ICICI account se paise kat gaye")
    state = call.flow.state
    out = await call.turn("OTP hai 4 8 2 9 1 7")
    assert out[0] == "STOP_SENSITIVE" and len(out) == 2
    assert call.flow.state == state
    assert call.of("flag")[-1]["kind"] == "sensitive"


async def test_request_for_officer_hands_over():
    call = Call()
    await call.flow.start()
    out = await call.turn("Mujhe kisi officer se baat karni hai")
    assert out == ["HANDOFF_SAVED"]          # nobody's phone can ring on a test call, so no "connecting you"
    assert call.of("call_ended")[0]["reason"] == "handoff"
    assert call.c.handoff_reason == "caller_asked_for_officer"


async def test_request_for_officer_is_put_through_when_a_phone_can_ring():
    call = Call()
    put_through = []

    async def transfer(summary):
        put_through.append(summary)
        return True
    call.flow.can_transfer = lambda: True
    call.flow.transfer = transfer
    await call.flow.start()
    await call.turn("Mere SBI account se 20,000 kat gaye")
    out = await call.turn("Mujhe kisi officer se baat karni hai")
    assert out == ["HANDOFF"] and put_through and "20,000" in put_through[0]
    assert call.of("handoff")[0]["transfer"] is True


async def test_digital_arrest_story_keeps_the_call_going():
    call = Call()
    await call.flow.start()
    out = await call.turn("CBI officer video call pe hai, bol raha hai arrest karega, maine 2 lakh bhej diye ICICI se abhi")
    assert "HANDOFF" not in out
    assert not call.of("call_ended")
    assert call.c.amount_inr.value == 200000 and call.c.bank.value == "ICICI"


async def test_silence_ladder_saves_partial_and_ends():
    call = Call()
    await call.flow.start()
    await call.flow.on_silence(5)
    await call.flow.on_silence(15)
    await call.flow.on_silence(30)
    assert call.says()[1:] == ["SILENCE_1", "SILENCE_2", "SILENCE_END"]
    assert call.of("sms") and call.of("call_ended")[0]["reason"] == "silence"


async def test_noise_reasks_one_detail_only():
    call = Call()
    await call.flow.start()
    await call.turn("Mere 20,000 rupaye kat gaye abhi abhi, bahut darr lag raha hai")
    await call.turn("nahi")
    assert call.says()[-1] == "ASK_bank"
    out = await call.turn("hmm")
    assert out == ["UNCLEAR", "ASK_bank"]
    out = await call.turn("Kotak")
    assert out == ["LOOKUP", "BANK_MATCH"]


async def test_consent_correction_changes_amount_and_rechecks():
    call = Call()
    await call.flow.start()
    await call.turn("Mere SBI account se 48,000 kat gaye aadha ghanta pehle")
    await call.turn("nahi")
    await call.turn("haan")
    out = await call.turn("nahi, amount galat hai")
    assert out == ["ASK_amount_inr"]
    out = await call.turn("45,000")
    assert out == ["LOOKUP", "BANK_MATCH"] and "45,000" in call.texts()[-1]
    await call.turn("haan")
    await call.turn("haan")
    assert call.c.amount_inr.value == 45000 and call.c.ack_no


async def test_ongoing_contact_gets_safety_advice():
    call = Call()
    await call.flow.start()
    await call.turn("Mere HDFC se 9,999 kat gaye 5 minute pehle")
    out = await call.turn("haan, woh abhi bhi call kar raha hai")
    assert out[0] == "SAFETY_YES"
    assert call.c.ongoing_contact is True


def test_helpers():
    assert apply_correction("412789032561", {"position": "last", "value": "7"}) == "412789032567"
    assert apply_correction("412789032561", {"position": "first", "value": "9"}) == "912789032561"
    assert spoken_digits("412789") == "4 1 2, 7 8 9"
    assert spoken_upi("refund.help@ybl") == "refund dot help at the rate Y B L"



async def test_strict_bank_finds_only_real_payments(monkeypatch):
    """Invite a lie: in strict mode an invented payment is not found and nothing is held;
    a payment made with Demo Pay is found among everyday debits, even with a rounded amount."""
    import govmock.app as gov
    monkeypatch.setattr(gov, "LEDGER_MODE", "strict")
    liar = Call(msisdn="+919811100001")
    await liar.flow.start()
    await liar.turn("Mere SBI account se 7,77,777 rupaye kat gaye, das minute pehle")
    out = await liar.turn("nahi")
    assert out[:2] == ["LOOKUP", "NO_MATCH"]
    gov.bank_pay(gov.PayReq(msisdn="+919811100002", bank="SBI", amount_inr=48230, to="refund.help@ybl"))
    real = Call(msisdn="+919811100002")
    real.now = datetime.now(IST).replace(second=0, microsecond=0)
    await real.flow.start()
    await real.turn("Mere SBI account se 48,000 rupaye kat gaye, abhi abhi")
    out = await real.turn("nahi")
    assert out[:2] == ["LOOKUP", "BANK_MATCH"]
    assert real.of("match")[-1]["candidate"]["amount_inr"] == 48230

"""Switching language on request, and English the Hindi transcriber wrote in Devanagari."""
from app.help.langask import asked_language, english_in_devanagari
from app.speech import stt
from app.config import settings
from test_help import Help


def test_requests_are_read_and_stories_are_not():
    assert asked_language("let's converse in English") == "en"
    assert asked_language("English mein baat karo") == "en"
    assert asked_language("इंग्लिश में बात करो") == "en"
    assert asked_language("Kannada") == "kn"
    assert asked_language("ಕನ್ನಡದಲ್ಲಿ ಮಾತಾಡಿ") == "kn"
    assert asked_language("मराठीत बोला") == "mr"
    assert asked_language("My employer is a Kannada film company and he did not pay my salary for three months") is None
    assert asked_language("Mere Axis account se paise gaye") is None


def test_english_in_devanagari():
    assert english_in_devanagari("हेलो माय सैलरी")
    assert english_in_devanagari("कैन यू टॉक")
    assert not english_in_devanagari("मेरी सैलरी नहीं मिली मालिक ने नहीं दी")
    assert not english_in_devanagari("Hello my salary")


async def test_asking_for_english_switches_the_call(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("let's converse in English")
    assert out[0] == "P_LANG_OK" and h.case.language == "en"
    assert h.texts()[-len(out)] == "Sure, let's talk in English."


async def test_a_question_is_not_taken_as_the_employer(tmp_path):
    h = Help(tmp_path)
    await h.flow.start()
    await h.turn("Maine teen mahine kaam kiya, November ki salary 12,000 rupaye nahi di malik ne")
    out = await h.turn("कैन यू टॉक")
    assert out == ["P_UNCLEAR"] and "employer" not in h.case.details


async def test_cloud_english_in_devanagari_is_heard_again_by_gemini(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "x")
    monkeypatch.setattr(settings, "google_tts_api_key", "x")
    monkeypatch.setattr(settings, "wispr_api_key", "")
    monkeypatch.setattr(settings, "stt_order", "cloud,gemini")
    monkeypatch.setattr(settings, "stt_rehear", True)

    async def cloud(*a, **k):
        return stt.Transcript("हेलो माय सैलरी इज नॉट पेड", "hi", 0.9, "cloud-speech", 300)

    async def gem(model, audio, mime):
        return stt.Transcript("Hello, my salary is not paid", "en", 0.9, model, 900)
    monkeypatch.setattr(stt, "_cloud_speech", cloud)
    monkeypatch.setattr(stt, "_gemini", gem)
    tr = await stt.transcribe(b"RIFF" + b"\0" * 100, "audio/wav", 8000, "hi")
    assert tr.text == "Hello, my salary is not paid" and tr.language == "en"

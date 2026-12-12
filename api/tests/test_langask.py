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


async def test_a_chosen_language_is_kept(tmp_path):
    from app.help.understand import Said
    h = Help(tmp_path, lang="en")
    h.case.details["lang_locked"] = True
    await h.flow.start()
    await h.flow.on_said("mera paisa account se chala gaya", Said(language="hi"))
    assert h.case.language == "en"


async def test_english_calls_listen_for_english_only(monkeypatch):
    seen = {}

    class R:
        status_code = 200
        text = ""
        def raise_for_status(self): pass
        def json(self): return {"results": [{"alternatives": [{"transcript": "fifteen thousand", "confidence": 0.9}], "languageCode": "en-in"}]}

    class Client:
        async def post(self, url, json=None, headers=None, timeout=None):
            seen.update(json["config"]); return R()
    monkeypatch.setattr(stt, "client", lambda: Client())
    monkeypatch.setattr(settings, "google_tts_api_key", "x")
    tr = await stt._cloud_speech(b"\0" * 3200, "audio/wav", 8000, "en")
    assert seen["languageCode"] == "en-IN" and seen["alternativeLanguageCodes"] == [] and tr.language == "en"


async def test_echo_during_the_bank_call_cannot_change_the_language(tmp_path):
    from app.help.understand import Said
    h = Help(tmp_path)
    await h.flow.start()
    await h.flow.set_state("CALLING")
    await h.flow.on_said("Axis Bank customer care, how may I help you?", Said(language="en"))
    await h.flow.on_said("let's talk in English", Said(language="en"))
    assert h.case.language == "hi"


async def test_tamil_and_bengali_beta(tmp_path):
    from app.nlu.rules import detect_language
    assert detect_language("என் பணம் போச்சு") == "ta" and detect_language("আমার টাকা চলে গেছে") == "bn"
    assert asked_language("தமிழில் பேசுங்கள்") == "ta" and asked_language("Bangla te kotha bolun") == "bn"
    h = Help(tmp_path)
    await h.flow.start()
    out = await h.turn("Tamil mein baat karo")
    assert out[0] == "P_LANG_OK" and h.case.language == "ta"
    assert h.texts()[-len(out)] == "சரி, இனி தமிழில் பேசலாம்."
    from app.help import lines as L
    assert L.line("P_PLAN_DEMO", "bn").startswith("এটা ডেমো")
    assert L.line("P_RETRY_ASK", "ta", office="X", minutes=5).startswith("X didn't")   # untranslated: English

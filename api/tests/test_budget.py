"""Hard spending caps per provider: past a cap, that provider is never called again."""
from datetime import datetime

import pytest

from app import budget
from app.config import settings
from app.flow import IST
from app.models import NLUResult
from app.nlu import haiku, gemini, understand
from app.speech import stt, tts

NOW = datetime(2026, 11, 30, 18, 40, tzinfo=IST)


@pytest.fixture(autouse=True)
def fresh_budget(monkeypatch, tmp_path):
    monkeypatch.setattr(budget, "_db", None)
    monkeypatch.setattr(budget, "_mem", {})
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "anthropic_cap_usd", 2.0)
    monkeypatch.setattr(settings, "gemini_cap_usd", 3.0)
    monkeypatch.setattr(settings, "google_cloud_cap_usd", 5.0)


def test_spend_adds_up_and_stops_at_the_cap():
    assert budget.ok("anthropic")
    budget.add("anthropic", 1.5)
    assert budget.ok("anthropic")
    budget.add("anthropic", 0.5)
    assert not budget.ok("anthropic")
    assert budget.ok("gemini")
    assert budget.report()["anthropic"] == {"spent_usd": 2.0, "cap_usd": 2.0}


async def test_haiku_is_charged_and_skipped_past_its_cap(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    calls = []

    async def fake_haiku(text, **kw):
        calls.append(text)
        return NLUResult(intent="answer", fields={"amount_inr": 48000, "_usage": {"in": 15_000_000, "out": 0}},
                         language="hi", source="haiku")

    monkeypatch.setattr(haiku, "parse", fake_haiku)
    res = await understand("48000 kat gaye", expecting=None, now=NOW)
    assert res.source == "haiku" and len(calls) == 1
    assert budget.spent("anthropic") == pytest.approx(1.5)
    await understand("48000 kat gaye", expecting=None, now=NOW)   # 3.0: over the cap now
    res = await understand("48000 kat gaye", expecting=None, now=NOW)
    assert len(calls) == 2 and res.source == "rules"
    assert not settings.has_nlu


async def test_capped_haiku_falls_through_to_gemini(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test")
    monkeypatch.setattr(settings, "gemini_api_key", "test")
    budget.add("anthropic", 2.0)

    async def boom(text, **kw):
        raise AssertionError("Haiku must not be called past its cap")

    async def fake_gemini(text, **kw):
        return NLUResult(intent="answer", fields={}, language="hi", source="gemini")

    monkeypatch.setattr(haiku, "parse", boom)
    monkeypatch.setattr(gemini, "parse", fake_gemini)
    res = await understand("paise kat gaye", expecting=None, now=NOW)
    assert res.source == "gemini"
    assert settings.has_nlu


async def test_speech_to_text_stops_past_the_gemini_cap(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test")
    monkeypatch.setattr(settings, "google_tts_api_key", "")
    budget.add("gemini", 3.0)

    async def boom(*a, **kw):
        raise AssertionError("Gemini must not be called past its cap")

    monkeypatch.setattr(stt, "_gemini", boom)
    assert await stt.transcribe(b"RIFF" + b"\0" * 100) is None
    assert not settings.has_stt
    assert budget.phone_blocked() == "gemini"


async def test_voice_plays_cached_lines_but_buys_nothing_new_past_its_cap(monkeypatch):
    monkeypatch.setattr(settings, "google_tts_api_key", "test")
    bought = []

    async def fake_request(text, voice, bcp47, fmt, rate):
        bought.append(text)
        return b"mp3"

    monkeypatch.setattr(tts, "_request", fake_request)
    data, cost, _ = await tts.synthesize("Namaste", "hi")
    assert data == b"mp3" and cost > 0 and budget.spent("google") == pytest.approx(cost)

    budget.add("google", 5.0)
    assert (await tts.synthesize("Namaste", "hi"))[0] == b"mp3"    # cached: still plays, free
    assert (await tts.synthesize("Naya vakya", "hi"))[0] is None   # new audio: not bought
    assert bought == ["Namaste"]
    assert not settings.has_tts


async def test_wispr_hears_first_and_google_takes_over_if_it_fails(monkeypatch):
    monkeypatch.setattr(settings, "wispr_api_key", "test")
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "google_tts_api_key", "test")
    tried = []

    async def fake_wispr(audio, lang_hint):
        tried.append("wispr")
        return stt.Transcript("48000 kat gaye", "hi", 0.8, "wispr", 300, 0.0)

    async def fake_cloud(audio, mime, rate, lang_hint):
        tried.append("cloud")
        return stt.Transcript("48000 kat gaye", "hi", 0.9, "cloud-speech", 900, 0.001)

    monkeypatch.setattr(stt, "_wispr", fake_wispr)
    monkeypatch.setattr(stt, "_cloud_speech", fake_cloud)
    wav = b"RIFF" + b"\0" * 100
    assert (await stt.transcribe(wav, "audio/wav", 16000)).provider == "wispr"

    async def down(audio, lang_hint):
        tried.append("wispr")
        raise RuntimeError("wispr down")

    monkeypatch.setattr(stt, "_wispr", down)
    assert (await stt.transcribe(wav, "audio/wav", 16000)).provider == "cloud-speech"
    assert tried == ["wispr", "wispr", "cloud"]
    assert (await stt.transcribe(wav, "audio/wav", 8000)).provider == "cloud-speech"   # phone audio: 8 kHz, not for Wispr

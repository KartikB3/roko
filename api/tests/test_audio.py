"""Phone audio reaches Wispr Flow as 16 kHz WAV, the only rate its API takes."""
import base64
import math
from array import array

from app.config import settings
from app.speech import stt
from app.speech.audio import upsample_2x, wav_bytes, wav_pcm


def tone(rate: int, secs: float = 0.5) -> bytes:
    return array("h", (int(8000 * math.sin(2 * math.pi * 440 * i / rate)) for i in range(int(rate * secs)))).tobytes()


def test_upsample_doubles_the_samples_and_keeps_the_signal():
    pcm = tone(8000)
    up = upsample_2x(pcm)
    a, b = array("h"), array("h")
    a.frombytes(pcm)
    b.frombytes(up)
    assert len(b) == 2 * len(a)
    assert all(b[2 * i] == a[i] for i in range(len(a)))


async def test_phone_audio_goes_to_wispr_at_16k(monkeypatch):
    seen = {}

    async def fake_wispr(audio, lang_hint):
        seen["rate"] = wav_pcm(audio)[1]
        return stt.Transcript("mere paise kat gaye", "hi", 0.8, "wispr", 10)

    monkeypatch.setattr(settings, "wispr_api_key", "test-key")
    monkeypatch.setattr(stt, "_wispr", fake_wispr)
    tr = await stt.transcribe(wav_bytes(tone(8000), 8000), "audio/wav", 8000)
    assert tr and tr.provider == "wispr" and seen["rate"] == 16000


async def test_speech_to_text_order_can_put_google_first(monkeypatch):
    from app.config import settings
    from app.speech import stt
    used = []

    async def fake_cloud(audio, mime, rate, lang):
        used.append("cloud")
        return stt.Transcript("namaste", "hi", 0.9, "cloud-speech", 5, 0.0)

    async def fake_gemini(model, audio, mime):
        used.append("gemini")
        return stt.Transcript("namaste", "hi", 0.9, model, 5, 0.0)
    monkeypatch.setattr(settings, "gemini_api_key", "x")
    monkeypatch.setattr(settings, "google_tts_api_key", "x")
    monkeypatch.setattr(stt, "_cloud_speech", fake_cloud)
    monkeypatch.setattr(stt, "_gemini", fake_gemini)
    wav = b"RIFF" + b"\x00" * 60
    monkeypatch.setattr(settings, "stt_order", "cloud,gemini")
    assert (await stt.transcribe(wav, "audio/wav", 8000)).provider == "cloud-speech"
    monkeypatch.setattr(settings, "stt_order", "wispr,gemini,cloud")
    assert (await stt.transcribe(wav, "audio/wav", 8000)).provider.startswith("gemini")
    assert used == ["cloud", "gemini"]

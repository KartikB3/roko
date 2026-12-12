"""Speech-to-text, in STT_ORDER (default Wispr Flow → Cloud Speech-to-Text → Gemini 3.5 Flash-Lite → Gemini 3.8 Flash).

Each provider is used only when its key is set.

Each provider gets a timeout; on a timeout or error the next one handles that turn."""
from __future__ import annotations

import asyncio
import base64
import logging
import time
from dataclasses import dataclass
from typing import Optional

from .. import budget
from ..config import settings
from ..http import client
from ..nlu.gemini import generate_json
from .audio import upsample_2x, wav_bytes, wav_pcm

log = logging.getLogger("roko.stt")

LANGS = ("hi", "mr", "en", "kn", "te", "ta", "bn")
BCP47 = {"hi": "hi-IN", "mr": "mr-IN", "en": "en-IN", "kn": "kn-IN", "te": "te-IN", "ta": "ta-IN", "bn": "bn-IN"}

PROMPT = """Transcribe this phone audio from a caller in India, word for word.
The caller may speak Hindi, Marathi, Kannada, Telugu, English or a mix. Write Hindi and Marathi words in Devanagari, Kannada in Kannada script, Telugu in Telugu script, and English words, company names and acronyms (BESCOM, SBI, KYC, OTP) in Latin script.
Write numbers as digits. Keep digits exactly as spoken, in order, without fixing or regrouping them. Write UPI IDs like name@bank.
If there is no clear speech, return empty text.
Return JSON with: text; language ("hi", "mr", "kn", "te" or "en": the main language, Hinglish is "hi"); confidence (0 to 1)."""

SCHEMA = {"type": "object", "properties": {
    "text": {"type": "string"},
    "language": {"type": "string", "enum": list(LANGS)},
    "confidence": {"type": "number"}}, "required": ["text", "language", "confidence"]}

PRICE_IN, PRICE_OUT = 0.50 / 1e6, 1.50 / 1e6   # Gemini 3.1 Flash-Lite audio in / text out, USD per token


@dataclass
class Transcript:
    text: str
    language: str
    confidence: float
    provider: str
    latency_ms: int
    cost_usd: float = 0.0


async def _gemini(model: str, audio: bytes, mime: str) -> Transcript:
    t0 = time.perf_counter()
    parts = [{"inlineData": {"mimeType": mime, "data": base64.b64encode(audio).decode()}}, {"text": PROMPT}]
    data = await generate_json(model, parts, SCHEMA, settings.stt_timeout_s)
    usage = data.pop("_usage", {})
    cost = usage.get("promptTokenCount", 0) * PRICE_IN + (usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)) * PRICE_OUT
    lang = data.get("language") if data.get("language") in LANGS else "hi"
    return Transcript((data.get("text") or "").strip(), lang, float(data.get("confidence") or 0.0),
                      model, int((time.perf_counter() - t0) * 1000), cost)


WISPR_URL = "https://platform-api.wisprflow.ai/api/v1/dash/api"


async def _wispr(audio: bytes, lang_hint: str) -> Transcript:
    """Wispr Flow REST transcription: base64 16 kHz WAV in, text and detected language out.
    The API returns no confidence, so a clear non-empty transcript counts as 0.8."""
    t0 = time.perf_counter()
    langs = {"mr": ["mr", "hi", "en"], "en": ["en", "hi"], "kn": ["kn", "en"], "te": ["te", "en"]}.get(lang_hint, ["hi", "en"])
    body = {"audio": base64.b64encode(audio).decode(), "language": langs,
            "context": {"app": {"type": "other", "name": "Roko voice assistant"},
                        "dictionary_context": ["Roko", "UPI", "OTP", "SBI", "HDFC", "ICICI", "UTR", "1930"]}}
    r = await client().post(WISPR_URL, json=body, headers={"Authorization": f"Bearer {settings.wispr_api_key}"},
                            timeout=settings.stt_timeout_s)
    if r.status_code in (400, 422):   # the OpenAPI spec also lists the legacy "properties" as required
        body["properties"] = {}
        r = await client().post(WISPR_URL, json=body, headers={"Authorization": f"Bearer {settings.wispr_api_key}"},
                                timeout=settings.stt_timeout_s)
    r.raise_for_status()
    data = r.json()
    text = (data.get("text") or "").strip()
    det = (data.get("detected_language") or lang_hint or "hi")[:2].lower()
    lang = det if det in LANGS else "hi"
    return Transcript(text, lang, 0.8 if text else 0.0, "wispr", int((time.perf_counter() - t0) * 1000), 0.0)


async def _cloud_speech(audio: bytes, mime: str, rate: int, lang_hint: str) -> Transcript:
    """Last resort: Cloud Speech-to-Text v1p1beta1 with Indian language alternatives."""
    t0 = time.perf_counter()
    primary = BCP47.get(lang_hint, "hi-IN")
    # Kannada and Telugu speakers mix in English more than Hindi; the rest keep Hindi/Marathi/English.
    pool = ("en-IN", "hi-IN") if lang_hint in ("kn", "te", "ta", "bn") else ("hi-IN", "mr-IN", "en-IN")
    # English: Indian English only. With Hindi allowed too, accented English is often "heard" as Hindi.
    alts = [] if lang_hint == "en" else [c for c in pool if c != primary]
    body = {"config": {"encoding": "LINEAR16", "sampleRateHertz": rate, "languageCode": primary,
                       "alternativeLanguageCodes": alts, "model": "latest_short"},
            "audio": {"content": base64.b64encode(audio).decode()}}
    url = "https://speech.googleapis.com/v1p1beta1/speech:recognize"
    headers = {"x-goog-api-key": settings.google_tts_api_key}
    r = await client().post(url, json=body, headers=headers, timeout=settings.stt_timeout_s)
    if r.status_code == 400 and "model" in r.text.lower():
        # Not every language has the latest_short model: try the default one before giving up.
        body["config"].pop("model")
        r = await client().post(url, json=body, headers=headers, timeout=settings.stt_timeout_s)
    r.raise_for_status()
    res = (r.json().get("results") or [{}])[0]
    alt = (res.get("alternatives") or [{}])[0]
    code = (res.get("languageCode") or primary).lower()
    lang = next((k for k, v in BCP47.items() if code.startswith(v[:2].lower())), "hi")
    secs = max(1, len(audio) // (rate * 2))
    return Transcript(alt.get("transcript", "").strip(), lang, float(alt.get("confidence") or 0.6),
                      "cloud-speech", int((time.perf_counter() - t0) * 1000), secs / 60 * 0.016)


async def transcribe(audio: bytes, mime: str = "audio/wav", rate: int = 16000, lang_hint: str = "hi") -> Optional[Transcript]:
    links: dict[str, list] = {"wispr": [], "gemini": [], "cloud": []}
    wispr_audio = audio
    if settings.wispr_api_key and mime == "audio/wav" and rate == 8000:
        try:   # phone audio: Wispr takes 16 kHz WAV only
            pcm, _ = wav_pcm(audio)
            wispr_audio = wav_bytes(upsample_2x(pcm), 16000)
        except Exception:
            wispr_audio = b""
    if settings.wispr_api_key and mime == "audio/wav" and rate in (8000, 16000) and wispr_audio:
        links["wispr"].append(("wispr", ""))
    if settings.gemini_api_key:
        links["gemini"] += [("gemini", settings.stt_model), ("gemini", settings.stt_fallback_model)]
    if settings.google_tts_api_key and mime == "audio/wav":
        links["cloud"].append(("cloud", ""))
    order = [k.strip() for k in settings.stt_order.split(",") if k.strip() in links]
    order += [k for k in ("wispr", "gemini", "cloud") if k not in order]
    chain = [link for k in order for link in links[k]]
    for kind, model in chain:
        provider = {"gemini": "gemini", "wispr": "wispr"}.get(kind, "google")
        if provider != "wispr" and not budget.ok(provider):   # Wispr publishes no price to count
            continue
        try:
            if kind == "wispr":
                tr = await asyncio.wait_for(_wispr(wispr_audio, lang_hint), timeout=settings.stt_timeout_s + 0.5)
            elif kind == "gemini":
                tr = await asyncio.wait_for(_gemini(model, audio, mime), timeout=settings.stt_timeout_s + 0.5)
            else:
                pcm = audio[44:] if audio[:4] == b"RIFF" else audio
                tr = await asyncio.wait_for(_cloud_speech(pcm, mime, rate, lang_hint), timeout=settings.stt_timeout_s + 0.5)
            if provider != "wispr":
                budget.add(provider, tr.cost_usd)
            if kind == "cloud" and settings.stt_rehear and settings.gemini_api_key and tr.text:
                from ..help.langask import english_in_devanagari
                if english_in_devanagari(tr.text):
                    # Cloud's Hindi model writes English as "हेलो माय सैलरी": let Gemini hear this turn again.
                    try:
                        g = await asyncio.wait_for(_gemini(settings.stt_model, audio, mime), timeout=settings.stt_timeout_s + 0.5)
                        budget.add("gemini", g.cost_usd)
                        if g.text:
                            return g
                    except Exception as e:
                        log.warning("stt re-hear failed: %s", repr(e)[:120])
            return tr
        except Exception as e:
            log.warning("stt %s %s failed: %s", kind, model, repr(e)[:200])
    return None

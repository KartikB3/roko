"""Speech-to-text: Gemini 3.1 Flash-Lite → Gemini 2.5 Flash → Cloud Speech-to-Text.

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

log = logging.getLogger("roko.stt")

PROMPT = """Transcribe this phone audio from a caller in India, word for word.
The caller may speak Hindi, Marathi, English or a mix. Write Hindi and Marathi words in Devanagari and English words in Latin script.
Write numbers as digits. Keep digits exactly as spoken, in order, without fixing or regrouping them. Write UPI IDs like name@bank.
If there is no clear speech, return empty text.
Return JSON with: text; language ("hi", "mr" or "en": the main language, Hinglish is "hi"); confidence (0 to 1)."""

SCHEMA = {"type": "object", "properties": {
    "text": {"type": "string"},
    "language": {"type": "string", "enum": ["hi", "mr", "en"]},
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
    lang = data.get("language") if data.get("language") in ("hi", "mr", "en") else "hi"
    return Transcript((data.get("text") or "").strip(), lang, float(data.get("confidence") or 0.0),
                      model, int((time.perf_counter() - t0) * 1000), cost)


async def _cloud_speech(audio: bytes, mime: str, rate: int, lang_hint: str) -> Transcript:
    """Last resort: Cloud Speech-to-Text v1p1beta1 with Indian language alternatives."""
    t0 = time.perf_counter()
    primary = {"hi": "hi-IN", "mr": "mr-IN", "en": "en-IN"}.get(lang_hint, "hi-IN")
    alts = [c for c in ("hi-IN", "mr-IN", "en-IN") if c != primary]
    body = {"config": {"encoding": "LINEAR16", "sampleRateHertz": rate, "languageCode": primary,
                       "alternativeLanguageCodes": alts, "model": "latest_short"},
            "audio": {"content": base64.b64encode(audio).decode()}}
    r = await client().post("https://speech.googleapis.com/v1p1beta1/speech:recognize", json=body,
                            headers={"x-goog-api-key": settings.google_tts_api_key}, timeout=settings.stt_timeout_s)
    r.raise_for_status()
    res = (r.json().get("results") or [{}])[0]
    alt = (res.get("alternatives") or [{}])[0]
    code = (res.get("languageCode") or primary).lower()
    lang = "mr" if code.startswith("mr") else "en" if code.startswith("en") else "hi"
    secs = max(1, len(audio) // (rate * 2))
    return Transcript(alt.get("transcript", "").strip(), lang, float(alt.get("confidence") or 0.6),
                      "cloud-speech", int((time.perf_counter() - t0) * 1000), secs / 60 * 0.016)


async def transcribe(audio: bytes, mime: str = "audio/wav", rate: int = 16000, lang_hint: str = "hi") -> Optional[Transcript]:
    chain = []
    if settings.gemini_api_key:
        chain += [("gemini", settings.stt_model), ("gemini", settings.stt_fallback_model)]
    if settings.google_tts_api_key and mime == "audio/wav":
        chain.append(("cloud", ""))
    for kind, model in chain:
        provider = "gemini" if kind == "gemini" else "google"
        if not budget.ok(provider):
            continue
        try:
            if kind == "gemini":
                tr = await asyncio.wait_for(_gemini(model, audio, mime), timeout=settings.stt_timeout_s + 0.5)
            else:
                pcm = audio[44:] if audio[:4] == b"RIFF" else audio
                tr = await asyncio.wait_for(_cloud_speech(pcm, mime, rate, lang_hint), timeout=settings.stt_timeout_s + 0.5)
            budget.add(provider, tr.cost_usd)
            return tr
        except Exception as e:
            log.warning("stt %s %s failed: %s", kind, model, repr(e)[:200])
    return None

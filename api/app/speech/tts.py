"""Text-to-speech with Google Cloud: Chirp 3 HD → WaveNet, cached on disk and in memory.

Roko's lines come from a fixed set of templates, so most audio is reused after the first
call. Browser calls get MP3; phone calls get 8 kHz mu-law for Twilio.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import logging
from collections import OrderedDict
from pathlib import Path
from typing import Optional

from .. import budget
from ..config import settings
from ..http import client
from ..templates import LANG_BCP47, LINES
from .audio import pcm16_to_ulaw, wav_to_pcm16

log = logging.getLogger("roko.tts")
URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
PRICE_PER_CHAR = 30 / 1e6   # Chirp 3 HD; WaveNet is cheaper

_mem: "OrderedDict[str, bytes]" = OrderedDict()
_lock = asyncio.Lock()


def _cache_dir() -> Path:
    d = settings.data_dir / "tts"
    d.mkdir(parents=True, exist_ok=True)
    return d


async def _request(text: str, voice: str, bcp47: str, fmt: str, rate: float) -> bytes:
    audio_cfg: dict = {"audioEncoding": "MP3"} if fmt == "mp3" else {"audioEncoding": "LINEAR16", "sampleRateHertz": 8000}
    if rate != 1.0:
        audio_cfg["speakingRate"] = rate
    body = {"input": {"text": text}, "voice": {"languageCode": bcp47, "name": f"{bcp47}-{voice}"}, "audioConfig": audio_cfg}
    headers = {"x-goog-api-key": settings.google_tts_api_key}
    r = await client().post(URL, json=body, headers=headers, timeout=settings.tts_timeout_s)
    if r.status_code == 400 and "speakingRate" in audio_cfg:   # some voices reject pace control
        audio_cfg.pop("speakingRate")
        r = await client().post(URL, json=body, headers=headers, timeout=settings.tts_timeout_s)
    r.raise_for_status()
    raw = base64.b64decode(r.json()["audioContent"])
    if fmt == "ulaw8k":
        pcm, _ = wav_to_pcm16(raw) if raw[:4] == b"RIFF" else (raw, 8000)
        return pcm16_to_ulaw(pcm)
    return raw


async def synthesize(text: str, lang: str, fmt: str = "mp3", slow: bool = False) -> tuple[Optional[bytes], float, str]:
    """Audio bytes (or None if every voice failed), cost in USD, and the voice used."""
    if not settings.google_tts_api_key or not text.strip():
        return None, 0.0, ""
    bcp47 = LANG_BCP47.get(lang, "hi-IN")
    rate = 0.85 if slow else 1.0
    for voice in (settings.tts_voice, settings.tts_fallback_voice, "Standard-A"):   # Standard-A exists for every language
        key = hashlib.sha1(f"{voice}|{bcp47}|{fmt}|{rate}|{text}".encode()).hexdigest()
        if key in _mem:
            _mem.move_to_end(key)
            return _mem[key], 0.0, voice
        path = _cache_dir() / f"{key}.{'mp3' if fmt == 'mp3' else 'ulaw'}"
        if path.exists():
            data = path.read_bytes()
            _remember(key, data)
            return data, 0.0, voice
        if not budget.ok("google"):
            continue   # cached audio above still plays; nothing new is bought past the cap
        try:
            data = await asyncio.wait_for(_request(text, voice, bcp47, fmt, rate), timeout=settings.tts_timeout_s + 0.5)
        except Exception as e:
            log.warning("tts %s failed: %s", voice, repr(e)[:200])
            continue
        try:
            path.write_bytes(data)
        except OSError:
            pass
        _remember(key, data)
        cost = len(text) * PRICE_PER_CHAR
        budget.add("google", cost)
        return data, cost, voice
    return None, 0.0, ""


def _remember(key: str, data: bytes) -> None:
    _mem[key] = data
    while len(_mem) > 400:
        _mem.popitem(last=False)


async def prewarm(formats: tuple[str, ...] = ("mp3",)) -> int:
    """Synthesise every fixed line once, so the first live call doesn't wait on the voice."""
    if not settings.google_tts_api_key:
        return 0
    n = 0
    async with _lock:
        for key, table in LINES.items():
            for lang, text in table.items():
                if "{" in text:
                    continue
                for fmt in formats:
                    data, _, _ = await synthesize(text, lang, fmt)
                    n += 1 if data else 0
    return n

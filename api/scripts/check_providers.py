"""Check every outside service configured in .env with one small request each.

It runs the whole AI chain without a microphone: Roko's voice says a sample complaint,
speech-to-text transcribes that audio, and understanding extracts the fields.

    cd api && python scripts/check_providers.py            # reads ../.env
"""
from __future__ import annotations

import asyncio
import os
import sys
import time
from datetime import datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")   # Devanagari on a Windows console
ROOT = Path(__file__).resolve().parents[2]
for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines() if (ROOT / ".env").exists() else []:
    if "=" in line and not line.lstrip().startswith("#"):
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())
os.environ.setdefault("DATA_DIR", "/tmp/roko-check")
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402

from app.config import settings  # noqa: E402
from app.flow import IST  # noqa: E402
from app.nlu import understand  # noqa: E402
from app.speech import stt, tts  # noqa: E402
from app.speech.audio import ulaw_to_pcm16, wav_bytes  # noqa: E402

SAMPLES = {
    "hi": "मेरे SBI खाते से 48,000 रुपये कट गए, आधा घंटा पहले।",
    "mr": "माझ्या स्टेट बँक खात्यातून 25,000 रुपये गेले, दहा मिनिटांपूर्वी.",
    "en": "Fifty thousand rupees went from my HDFC account twenty minutes ago.",
}


def ok(flag: bool) -> str:
    return "OK  " if flag else "FAIL"


async def main() -> None:
    print(f"Keys missing: {', '.join(settings.missing_keys()) or 'none'}\n")
    for lang, text in SAMPLES.items():
        print(f"── {lang} ─────────────────────────────")
        t0 = time.perf_counter()
        mp3, _, voice = await tts.synthesize(text, lang, "mp3")
        print(f"{ok(bool(mp3))} voice (browser)  {voice or '-'}  {len(mp3 or b'')} bytes  {int((time.perf_counter() - t0) * 1000)} ms")
        t0 = time.perf_counter()
        ulaw, _, voice8 = await tts.synthesize(text, lang, "ulaw8k")
        print(f"{ok(bool(ulaw))} voice (phone)    {voice8 or '-'}  {len(ulaw or b'')} bytes  {int((time.perf_counter() - t0) * 1000)} ms")
        heard = text
        if ulaw and settings.has_stt:
            wav = wav_bytes(ulaw_to_pcm16(ulaw), 8000)
            tr = await stt.transcribe(wav, "audio/wav", 8000, lang_hint=lang)
            print(f"{ok(bool(tr and tr.text))} speech-to-text   {tr.provider if tr else '-'}  {tr.latency_ms if tr else '-'} ms  conf {tr.confidence if tr else '-'}")
            if tr:
                print(f"     heard: {tr.text}")
                heard = tr.text
        t0 = time.perf_counter()
        res = await understand(heard, expecting=None, now=datetime.now(IST), context={})
        good = res.fields.get("amount_inr") is not None and res.fields.get("bank") is not None
        print(f"{ok(good)} understanding    {res.source}  {int((time.perf_counter() - t0) * 1000)} ms  intent={res.intent} lang={res.language}")
        print(f"     fields: {res.fields}")
        if res.gloss_en:
            print(f"     gloss:  {res.gloss_en}")
        print()

    if settings.twilio_account_sid and settings.twilio_auth_token:
        auth = (settings.twilio_account_sid, settings.twilio_auth_token)
        base = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}"
        async with httpx.AsyncClient(auth=auth, timeout=10) as c:
            acct = await c.get(f"{base}.json")
            print(f"{ok(acct.status_code == 200)} Twilio account   status={acct.json().get('status') if acct.status_code == 200 else acct.status_code}"
                  f"  type={acct.json().get('type') if acct.status_code == 200 else '-'}")
            nums = await c.get(f"{base}/IncomingPhoneNumbers.json")
            want = f"{settings.public_base_url}/twilio/voice"
            for n in nums.json().get("incoming_phone_numbers", []) if nums.status_code == 200 else []:
                match = n.get("voice_url") == want
                print(f"{ok(match)} number {n['phone_number']}  voice_url={n.get('voice_url')}  (want {want})")
    else:
        print("Twilio: not configured")

    if settings.public_base_url:
        try:
            r = httpx.get(f"{settings.public_base_url}/api/health", timeout=10)
            print(f"{ok(r.status_code == 200)} voice server     {settings.public_base_url}  mode={r.json().get('mode')}")
        except Exception as e:
            print(f"FAIL voice server     {settings.public_base_url}  {e}")


if __name__ == "__main__":
    asyncio.run(main())

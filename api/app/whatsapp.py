"""WhatsApp: forward Roko any message, screenshot or voice note, get the verdict back.

Twilio's WhatsApp sandbox posts each incoming message to /twilio/whatsapp. Roko answers the
webhook at once (Twilio waits only seconds) and replies through Twilio's Messages API: the
verdict with its reasons as text, and the same as a voice note in the person's language.

- The webhook must carry Twilio's signature. Media is fetched only from Twilio's own hosts.
- Each sender gets WHATSAPP_PER_HOUR replies an hour, the server WHATSAPP_PER_DAY a day.
- Nothing is stored but the shared scam memory's usual entries (hashed numbers) and a
  voice note kept in memory for an hour so Twilio can fetch it.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import secrets
import time
from typing import Optional
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import Response

from . import budget
from .check import check as run_check
from .check import screenshot as SS
from .config import settings
from .help import lines as L
from .http import client
from .nlu import rules

log = logging.getLogger("roko.whatsapp")

MEDIA: dict[str, tuple[float, bytes, str]] = {}          # token -> (expiry, bytes, mime): voice notes for Twilio
_hits: dict[str, list[float]] = {}
_day: dict[str, int] = {}
_lang: dict[str, str] = {}                                # sender -> last language, for "help" replies
_tasks: set[asyncio.Task] = set()

STAMP = {"scam": "🚩 SCAM", "suspicious": "⚠️ SUSPICIOUS", "no_red_flags": "✅ NO RED FLAGS", "need_more": "❓ NEED MORE"}
WELCOME = {
    "en": "Hi, I'm Roko, an AI that checks messages for scams. Forward me any message, a screenshot, or a voice note, and I'll tell you if it's a scam and why. I never ask for money or an OTP.",
    "hi": "नमस्ते, मैं रोको हूँ, एक AI जो मैसेज में धोखा पकड़ता है। कोई भी मैसेज, स्क्रीनशॉट या वॉइस नोट मुझे फ़ॉरवर्ड कीजिए, मैं बताऊँगा कि ये धोखा है या नहीं, और क्यों। मैं कभी पैसे या OTP नहीं माँगता।",
    "mr": "नमस्कार, मी रोको, मेसेजमधली फसवणूक ओळखणारा AI. कोणताही मेसेज, स्क्रीनशॉट किंवा व्हॉइस नोट मला फॉरवर्ड करा, तो फसवा आहे का आणि का, ते मी सांगेन. मी कधीही पैसे किंवा OTP मागत नाही.",
    "kn": "ನಮಸ್ಕಾರ, ನಾನು ರೋಕೋ, ಮೆಸೇಜ್‌ಗಳಲ್ಲಿ ಮೋಸ ಪತ್ತೆ ಮಾಡುವ AI. ಯಾವುದೇ ಮೆಸೇಜ್, ಸ್ಕ್ರೀನ್‌ಶಾಟ್ ಅಥವಾ ವಾಯ್ಸ್ ನೋಟ್ ನನಗೆ ಫಾರ್ವರ್ಡ್ ಮಾಡಿ, ಅದು ಮೋಸವೇ ಮತ್ತು ಏಕೆ ಎಂದು ಹೇಳುತ್ತೇನೆ. ನಾನು ಎಂದಿಗೂ ಹಣ ಅಥವಾ OTP ಕೇಳುವುದಿಲ್ಲ.",
    "te": "నమస్కారం, నేను రోకో, మెసేజ్‌లలో మోసాన్ని పట్టుకునే AI. ఏ మెసేజ్, స్క్రీన్‌షాట్ లేదా వాయిస్ నోట్ అయినా నాకు ఫార్వర్డ్ చేయండి, అది మోసమా కాదా, ఎందుకో చెప్తాను. నేను ఎప్పుడూ డబ్బు గానీ OTP గానీ అడగను.",
}
HEARD = {"en": "I heard:", "hi": "मैंने सुना:", "mr": "मी ऐकलं:", "kn": "ನಾನು ಕೇಳಿದ್ದು:", "te": "నేను విన్నది:"}
READ = {"en": "I read:", "hi": "मैंने पढ़ा:", "mr": "मी वाचलं:", "kn": "ನಾನು ಓದಿದ್ದು:", "te": "నేను చదివింది:"}
FOOT = {"en": "Checked by Roko, an AI, against India's rules. Never share an OTP or PIN.",
        "hi": "रोको (एक AI) ने भारत के नियमों से जाँचा। OTP या PIN कभी किसी को मत बताइए।",
        "mr": "रोको (एक AI) ने भारताच्या नियमांनुसार तपासलं. OTP किंवा PIN कधीही कोणाला सांगू नका.",
        "kn": "ರೋಕೋ (ಒಂದು AI) ಭಾರತದ ನಿಯಮಗಳ ಪ್ರಕಾರ ಪರಿಶೀಲಿಸಿದೆ. OTP ಅಥವಾ PIN ಯಾರಿಗೂ ಹೇಳಬೇಡಿ.",
        "te": "రోకో (ఒక AI) భారత నియమాల ప్రకారం చెక్ చేసింది. OTP లేదా PIN ఎవరికీ చెప్పకండి."}
LIMIT = {"en": "That's a lot of checks for now. Try again in a little while.",
         "hi": "अभी बहुत सारे मैसेज हो गए। थोड़ी देर बाद फिर भेजिए।"}
CANT = {"en": "Sorry, I couldn't read that. Forward the message as text instead.",
        "hi": "माफ़ कीजिए, मैं इसे पढ़ नहीं पाया। मैसेज को टेक्स्ट में फ़ॉरवर्ड कीजिए।"}
GREETINGS = {"hi", "hello", "hey", "help", "start", "join", "namaste", "नमस्ते", "ನಮಸ್ಕಾರ", "నమస్కారం", "नमस्कार", "menu"}


def _valid(request: Request, form: dict) -> bool:
    if not settings.twilio_auth_token:
        return False
    from .twilio import _valid_signature
    url = f"{settings.public_base_url}/twilio/whatsapp"
    return _valid_signature(url, {k: str(v) for k, v in form.items()}, request.headers.get("X-Twilio-Signature", ""))


def _allowed(sender: str) -> bool:
    now = time.time()
    hits = [t for t in _hits.get(sender, []) if now - t < 3600]
    day = time.strftime("%Y-%m-%d")
    if len(hits) >= settings.whatsapp_per_hour or _day.get(day, 0) >= settings.whatsapp_per_day:
        _hits[sender] = hits
        return False
    hits.append(now)
    _hits[sender] = hits
    _day[day] = _day.get(day, 0) + 1
    return True


def _twilio_media_url(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return urlparse(url).scheme == "https" and (host == "api.twilio.com" or host.endswith(".twilio.com"))


async def _fetch_media(url: str) -> tuple[bytes, str]:
    if not _twilio_media_url(url):
        raise ValueError("media not from Twilio")
    r = await client().get(url, auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                           follow_redirects=True, timeout=15)
    r.raise_for_status()
    if len(r.content) > 8_000_000:
        raise ValueError("media too big")
    return r.content, (r.headers.get("content-type") or "").split(";")[0].strip().lower()


async def _transcribe(audio: bytes, mime: str, lang: str):
    """A voice note (WhatsApp sends OGG/Opus): Gemini reads it directly; Google's STT as a fallback."""
    from .speech import stt
    if settings.gemini_api_key and budget.ok("gemini"):
        try:
            tr = await asyncio.wait_for(stt._gemini(settings.stt_model, audio, mime or "audio/ogg"), timeout=12)
            if tr.text:
                budget.add("gemini", tr.cost_usd)
                return tr
        except Exception as e:
            log.info("gemini voice note failed: %r", e)
    if settings.google_tts_api_key and budget.ok("google"):
        import base64
        primary = stt.BCP47.get(lang, "hi-IN")
        for rate in (16000, 48000):
            body = {"config": {"encoding": "OGG_OPUS", "sampleRateHertz": rate, "languageCode": primary,
                               "alternativeLanguageCodes": [c for c in ("hi-IN", "en-IN") if c != primary]},
                    "audio": {"content": base64.b64encode(audio).decode()}}
            r = await client().post("https://speech.googleapis.com/v1p1beta1/speech:recognize", json=body,
                                    headers={"x-goog-api-key": settings.google_tts_api_key}, timeout=12)
            if r.status_code == 200:
                res = (r.json().get("results") or [{}])[0]
                text = ((res.get("alternatives") or [{}])[0].get("transcript") or "").strip()
                if text:
                    return stt.Transcript(text, rules.detect_language(text), 0.7, "cloud-speech", 0, 0.0)
    return None


def reply_text(report, lang: str, prefix: str = "") -> str:
    lines = [STAMP[report.verdict]]
    if prefix:
        lines.append(prefix)
    reds = [c for c in report.checks if c.status == "fail"][:3]
    ambers = [c for c in report.checks if c.status == "warn"][:2]
    for c in reds:
        key = f"C_{c.id}"
        lines.append("• " + (L.line(key, lang, **{k: str(v) for k, v in c.data.items()}) if key in L.LINES else c.detail))
    if report.verdict == "scam":
        lines.append(L.line("P_SCAM_NEXT", lang))
    elif report.verdict == "suspicious":
        lines.append(L.line("P_CHECK_SUSPICIOUS", lang))
        lines += ["• " + c.detail for c in ambers]
    elif report.verdict == "no_red_flags":
        lines += [L.line("P_CHECK_CLEAN", lang), L.line("P_CHECK_SAFE_HABITS", lang)]
    else:
        lines.append(L.line("P_CHECK_NEED_MORE", lang))
    if report.call:
        lines.append(L.line("P_CHECK_CONFIRM", lang, office=report.call["name"]) +
                     (f" {report.call['number']}" if report.call.get("number") else ""))
    lines.append("— " + L.pick(FOOT, lang))
    return "\n".join(lines)


def spoken(report, lang: str) -> str:
    reds = [c for c in report.checks if c.status == "fail" and f"C_{c.id}" in L.LINES][:2]
    if report.verdict == "scam":
        reasons = " ".join(L.line(f"C_{c.id}", lang, **{k: str(v) for k, v in c.data.items()}) for c in reds)
        return L.line("P_CHECK_SCAM", lang, reasons=reasons) + " " + L.line("P_SCAM_NEXT", lang)
    if report.verdict == "suspicious":
        return L.line("P_CHECK_SUSPICIOUS", lang)
    if report.verdict == "no_red_flags":
        return L.line("P_CHECK_CLEAN", lang) + " " + L.line("P_CHECK_SAFE_HABITS", lang)
    return L.line("P_CHECK_NEED_MORE", lang)


async def send(to: str, from_: str, body: str, media_url: Optional[str] = None) -> None:
    data = {"To": to, "From": from_, "Body": body[:1500]}
    if media_url:
        data["MediaUrl"] = media_url
    r = await client().post(f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json",
                            data=data, auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=10)
    if r.status_code >= 400:
        log.warning("whatsapp send failed: %s %s", r.status_code, r.text[:200])


async def _voice_note(text: str, lang: str) -> Optional[str]:
    if not settings.google_tts_api_key or not settings.public_base_url:
        return None
    from .speech import tts
    audio, cost, _ = await tts.synthesize(text, lang, "mp3")
    if not audio:
        return None
    budget.add("google", cost)
    now = time.time()
    for k in [k for k, (exp, _, _) in MEDIA.items() if exp < now]:
        MEDIA.pop(k, None)
    token = secrets.token_urlsafe(16)
    MEDIA[token] = (now + 3600, audio, "audio/mpeg")
    return f"{settings.public_base_url}/media/{token}.mp3"


async def handle(form: dict) -> None:
    sender, ours = str(form.get("From", "")), str(form.get("To", ""))
    who = "wa:" + hashlib.sha256(sender.encode()).hexdigest()[:16]
    body = str(form.get("Body") or "").strip()
    n_media = int(form.get("NumMedia") or 0)
    lang = rules.detect_language(body) if body else _lang.get(sender, "en")
    if not _allowed(sender):
        await send(sender, ours, L.pick(LIMIT, lang))
        return
    if not n_media and (body.lower().strip(" !.?") in GREETINGS or not body):
        await send(sender, ours, L.pick(WELCOME, lang))
        return
    prefix, text, snd = "", body, ""
    if n_media:
        url, mime = str(form.get("MediaUrl0", "")), str(form.get("MediaContentType0", "")).lower()
        try:
            data, got = await _fetch_media(url)
            mime = got or mime
            if mime.startswith("image/"):
                seen = await SS.read(data, mime if mime in SS.MIMES else "image/jpeg")
                t2, snd = SS.as_check_input(seen)
                text = (body + "\n" + t2).strip() if body else t2
                prefix = f"{L.pick(READ, lang)} {seen['sender'] + ': ' if seen.get('sender') else ''}{seen['text'][:160]}"
                lang = rules.detect_language(seen["text"]) or lang
            elif mime.startswith("audio/"):
                tr = await _transcribe(data, mime, _lang.get(sender, lang))
                if not tr:
                    raise ValueError("no transcript")
                text = tr.text
                lang = tr.language if tr.language in L.LANGS else lang
                prefix = f"{L.pick(HEARD, lang)} “{tr.text[:200]}”"
            else:
                raise ValueError("unsupported media")
        except SS.CantRead as e:
            await send(sender, ours, e.reason)
            return
        except Exception as e:
            log.info("whatsapp media failed: %r", e)
            await send(sender, ours, L.pick(CANT, lang))
            return
    _lang[sender] = lang
    report = await run_check(text[:3000], snd, "", visitor=who, source="whatsapp")
    note = await _voice_note(spoken(report, lang), lang)
    await send(sender, ours, reply_text(report, lang, prefix), note)


async def webhook(request: Request) -> Response:
    form = dict((await request.form()).items())
    if not _valid(request, form):
        log.warning("rejected a WhatsApp webhook without a valid signature")
        return Response(status_code=403)
    t = asyncio.create_task(_safe(form))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return Response('<?xml version="1.0" encoding="UTF-8"?><Response/>', media_type="application/xml")


async def _safe(form: dict) -> None:
    try:
        await handle(form)
    except Exception:
        log.exception("whatsapp message failed")


def media(token: str) -> Response:
    token = re.sub(r"\.mp3$", "", token)
    item = MEDIA.get(token)
    if not item or item[0] < time.time():
        return Response(status_code=404)
    return Response(item[1], media_type=item[2], headers={"Cache-Control": "no-store"})

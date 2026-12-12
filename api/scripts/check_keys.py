"""Check every key Roko uses with one small real request each. Prints OK or FAIL and why,
never a key or a token. Run it on your laptop after filling .env (repo root):

    cd api && python scripts/check_keys.py
    cd api && python scripts/check_keys.py --server https://<voice-server>     # + the deployed server
    cd api && python scripts/check_keys.py --call 9876543210                   # + a real test call (about Rs 2)

Exit code 0 when everything needed for Call me passes.
"""
from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "api"))


def load_env(path: Path) -> list[str]:
    """Read KEY=value lines from .env into the environment (values already set win)."""
    found = []
    if not path.exists():
        return found
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if v and k.isupper():
            os.environ.setdefault(k, v)
            found.append(k)
    return found


RESULTS: list[tuple[str, bool, str, bool]] = []   # name, ok, detail, needed for Call me


def report(name: str, ok: bool, detail: str, needed: bool = True) -> None:
    RESULTS.append((name, ok, detail, needed))
    mark = "OK  " if ok else ("FAIL" if needed else "skip")
    print(f"  {mark}  {name}: {detail}")


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default=str(ROOT / ".env"))
    ap.add_argument("--server", help="deployed voice server URL, to check /api/health")
    ap.add_argument("--call", help="an Indian mobile to ring with a short test message")
    args = ap.parse_args()

    found = load_env(Path(args.env))
    from app import http
    from app.config import settings
    from app.speech import audio, stt, tts

    print(f"\n.env: {len(found)} settings found in {args.env}")
    for name in ("ACCESS_SECRET", "CONSOLE_PASSCODE", "JUDGE_CODE"):
        report(name, bool(os.environ.get(name)), "set" if os.environ.get(name) else "missing")
    print(f"  info  Twilio quotas: {settings.twilio_daily_cap_usd:g} USD a day (worst case reserved before each call), "
          f"{settings.twilio_calls_per_day} calls a day, stop below a {settings.twilio_balance_floor_usd:g} USD balance; "
          f"inbound calls {'on' if settings.inbound_calls else 'refused'}")

    print("\nVoice (Google Text-to-Speech)")
    wav = b""
    if not settings.google_tts_api_key:
        report("GOOGLE_TTS_API_KEY", False, "missing: Call me can't speak without it")
    else:
        t0 = time.perf_counter()
        data, _, voice = await tts.synthesize("नमस्ते, बिजली का बिल बाकी नहीं है।", "hi", fmt="ulaw8k")
        ms = int((time.perf_counter() - t0) * 1000)
        report("GOOGLE_TTS_API_KEY", bool(data), f"{voice}, {len(data or b'')} bytes in {ms} ms" if data
               else "request refused: is the Text-to-Speech API enabled for this key?")
        if data:
            wav = audio.wav_bytes(audio.ulaw_to_pcm16(data), 8000)

    print("\nSpeech-to-text (each provider on its own, on phone-quality audio of that sentence)")
    if not wav:
        report("speech-to-text", False, "needs the voice key first to make test audio")
    else:
        ok_any = False
        if settings.wispr_api_key:
            try:
                pcm, _ = audio.wav_pcm(wav)
                tr = await stt._wispr(audio.wav_bytes(audio.upsample_2x(pcm), 16000), "hi")
                report("WISPR_API_KEY", bool(tr.text), f'"{tr.text[:50]}" in {tr.latency_ms} ms', needed=False)
                ok_any |= bool(tr.text)
            except Exception as e:
                report("WISPR_API_KEY", False, f"refused: {repr(e)[:90]}", needed=False)
        else:
            report("WISPR_API_KEY", False, "not set", needed=False)
        if settings.gemini_api_key:
            for model in (settings.stt_model, settings.stt_fallback_model):
                t0 = time.perf_counter()
                try:
                    tr = await asyncio.wait_for(stt._gemini(model, wav, "audio/wav"), timeout=20)
                    ms = int((time.perf_counter() - t0) * 1000)
                    slow = ms > settings.stt_timeout_s * 1000
                    report(f"Gemini speech ({model})", bool(tr.text) and not slow,
                           f'"{tr.text[:50]}" in {ms} ms' + (f" (over the {settings.stt_timeout_s:g} s limit a call allows)" if slow else ""),
                           needed=False)
                    ok_any |= bool(tr.text) and not slow
                except Exception as e:
                    report(f"Gemini speech ({model})", False, f"{type(e).__name__} after {int((time.perf_counter() - t0) * 1000)} ms: "
                           f"{str(e)[:80]}", needed=False)
        else:
            report("GEMINI_API_KEY", False, "not set", needed=False)
        try:
            tr = await stt._cloud_speech(wav[44:], "audio/wav", 8000, "hi")
            report("Google Speech-to-Text (same Google key)", bool(tr.text), f'"{tr.text[:50]}" in {tr.latency_ms} ms', needed=False)
            ok_any |= bool(tr.text)
        except Exception as e:
            report("Google Speech-to-Text (same Google key)", False, f"refused: {repr(e)[:90]}", needed=False)
        report("speech-to-text overall", ok_any, "at least one provider works" if ok_any else "no provider works: phone calls can't hear callers")

    print("\nKannada and Telugu (speak a sentence, then hear it back with Google Speech-to-Text)")
    if not settings.google_tts_api_key:
        report("Kannada/Telugu", False, "needs the voice key", needed=False)
    else:
        for lang, sentence in (("kn", "ನಮಸ್ಕಾರ, ನನ್ನ ಹೆಸರು ಲಕ್ಷ್ಮಿ. ಮೆಸೇಜ್ ಬಂತು."), ("te", "నమస్కారం, నా పేరు లక్ష్మి. మెసేజ్ వచ్చింది.")):
            data, _, voice = await tts.synthesize(sentence, lang, fmt="ulaw8k")
            if not data:
                report(f"{lang} voice", False, "no voice answered for this language", needed=False)
                continue
            report(f"{lang} voice", True, voice, needed=False)
            try:
                pcm = audio.ulaw_to_pcm16(data)
                tr = await stt._cloud_speech(audio.wav_bytes(pcm, 8000)[44:], "audio/wav", 8000, lang)
                report(f"{lang} speech-to-text", bool(tr.text) and (tr.language or "").split("-")[0] == lang, f'"{tr.text[:50]}" read as {tr.language}', needed=False)
            except Exception as e:
                report(f"{lang} speech-to-text", False, f"refused: {repr(e)[:90]}", needed=False)

    print("\nIs this real? (live lookups the message checker uses)")
    from app.check import live as CL
    try:
        when = await asyncio.wait_for(CL.registered("google.com"), timeout=8)
        report("Domain age (RDAP)", bool(when), f"google.com registered {when.year}" if when else "no record returned", needed=False)
    except Exception as e:
        report("Domain age (RDAP)", False, f"unreachable: {repr(e)[:80]}", needed=False)
    if not settings.web_risk_api_key:
        report("Google Web Risk", False, "off (WEB_RISK=0 or no Google key)", needed=False)
    else:
        try:
            threats = await asyncio.wait_for(CL.web_risk("http://testsafebrowsing.appspot.com/s/phishing.html"), timeout=8)
            if threats is None:
                report("Google Web Risk", False, "refused: enable the Web Risk API in the key's project AND add it to the key's "
                       "API restrictions (Credentials > the key > API restrictions)", needed=False)
            else:
                report("Google Web Risk", bool(threats), f"Google's test phishing page is listed as {threats}" if threats
                       else "answered, but didn't list Google's own test page", needed=False)
        except Exception as e:
            report("Google Web Risk", False, f"unreachable: {repr(e)[:80]}", needed=False)

    print("\nUnderstanding")
    if settings.gemini_api_key:
        from app.help import understand as U
        from app.outcall import hear as H
        tests = [("the caller", lambda: U._gemini("MSEDCL ka message aaya, aaj raat bijli kat jayegi, officer ko call karo", None)),
                 ("the caller, warm", lambda: U._gemini("Haan, call kar do", "yes_no")),
                 ("an office", lambda: H._gemini("Is consumer number par koi bakaya nahi hai", "verify",
                                                 "Is any bill unpaid on this consumer number?", datetime.now()))]
        for label, run in tests:
            t0 = time.perf_counter()
            try:
                data = await asyncio.wait_for(run(), timeout=20)
                ms = int((time.perf_counter() - t0) * 1000)
                slow = ms > settings.nlu_timeout_s * 1000
                what = data.get("situation") or data.get("yes_no") or data.get("answer")
                report(f"Gemini reading {label} ({settings.nlu_fallback_model})", not slow,
                       f"'{what}' in {ms} ms" + (f" (over the {settings.nlu_timeout_s:g} s limit: rules would answer)" if slow else ""),
                       needed=False)
            except Exception as e:
                report(f"Gemini reading {label} ({settings.nlu_fallback_model})", False,
                       f"{type(e).__name__} after {int((time.perf_counter() - t0) * 1000)} ms: {str(e)[:80]}", needed=False)
    if settings.anthropic_api_key:
        try:
            from app.nlu import haiku
            t0 = time.perf_counter()
            res = await haiku.parse(sample, expecting=None, now=datetime.now(), context={})
            report("ANTHROPIC_API_KEY", True, f"{settings.nlu_model} answered in {int((time.perf_counter() - t0) * 1000)} ms "
                   f"(intent: {getattr(res, 'intent', '?')})", needed=False)
        except Exception as e:
            report("ANTHROPIC_API_KEY", False, f"refused: {repr(e)[:90]}", needed=False)
    else:
        report("ANTHROPIC_API_KEY", False, "not set: Gemini or the rules understand instead", needed=False)
    who = "Haiku" if settings.anthropic_api_key else ("Gemini" if settings.gemini_api_key else "the built-in rules")
    print(f"  info  understanding on calls: {who}, then the built-in rules if it's slow or fails; "
          f"speech-to-text order: {settings.stt_order}")

    print("\nPhone line (Twilio)")
    if not (settings.twilio_account_sid and settings.twilio_auth_token):
        report("TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN", False, "missing")
    else:
        auth = (settings.twilio_account_sid, settings.twilio_auth_token)
        base = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}"
        try:
            r = await http.client().get(f"{base}.json", auth=auth, timeout=10)
            r.raise_for_status()
            acct = r.json()
            trial = acct.get("type") == "Trial"
            report("TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN", acct.get("status") == "active",
                   f"account {acct.get('status')}, type {acct.get('type')}")
            report("Twilio upgraded", not trial, "trial: only verified numbers, with a notice and keypress; add $20 to upgrade"
                   if trial else "full account")
            r = await http.client().get(f"{base}/IncomingPhoneNumbers.json", params={"PhoneNumber": settings.twilio_number},
                                        auth=auth, timeout=10)
            nums = r.json().get("incoming_phone_numbers", []) if r.status_code == 200 else []
            voice = bool(nums and nums[0].get("capabilities", {}).get("voice"))
            report("TWILIO_NUMBER", voice, f"{settings.twilio_number[:3]}…{settings.twilio_number[-4:]} on this account, voice on"
                   if voice else "not found on this account (write it as +1…, exactly as bought)")
            try:
                from app import verify
                await verify.service_sid()
                report("Twilio Verify (one-time codes)", True, "service ready", needed=False)
            except Exception as e:
                report("Twilio Verify (one-time codes)", False, f"{repr(e)[:80]}: public Call me needs it; judges don't",
                       needed=False)
            r = await http.client().get(f"{base}/Balance.json", auth=auth, timeout=10)
            if r.status_code == 200:
                b = r.json()
                report("Twilio balance", float(b.get("balance", 0)) >= 5, f"{b.get('balance')} {b.get('currency')}", needed=False)
        except Exception as e:
            report("TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN", False, f"refused: {repr(e)[:90]}")

    if args.call:
        from app.main import _indian_mobile
        to = _indian_mobile(args.call)
        if not to:
            report("test call", False, "give a 10-digit Indian mobile")
        elif not settings.twilio_number:
            report("test call", False, "TWILIO_NUMBER missing")
        else:
            twiml = ('<Response><Pause length="1"/><Say voice="Google.hi-IN-Standard-A" language="hi-IN">'
                     'नमस्ते। यह रोको की टेस्ट कॉल है। अगर आप यह सुन पा रहे हैं, तो फ़ोन लाइन ठीक है।</Say></Response>')
            try:
                r = await http.client().post(f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json",
                                             data={"To": to, "From": settings.twilio_number, "Twiml": twiml,
                                                   "TimeLimit": "60"},
                                             auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=10)
                if r.status_code >= 400:
                    j = r.json()
                    hint = {21215: "turn on India in Voice > Settings > Geo permissions",
                            21219: "trial account: verify this number in Twilio, or upgrade",
                            21210: "TWILIO_NUMBER isn't a number on this account"}.get(j.get("code"), j.get("message", ""))
                    report("test call", False, f"Twilio error {j.get('code')}: {hint}")
                else:
                    report("test call", True, f"placed to {to[:5]}…{to[-2:]}; your phone should ring within 10 s")
            except Exception as e:
                report("test call", False, f"refused: {repr(e)[:90]}")

    if args.server:
        print("\nDeployed server")
        url = args.server.rstrip("/")
        try:
            r = await http.client().get(f"{url}/api/health", timeout=15)
            h = r.json()
            report("server reachable", r.status_code == 200, f"{url}/api/health")
            report("server: Call me on", bool(h.get("call_me")), "Twilio + voice keys present" if h.get("call_me")
                   else "Twilio or voice key missing on the server")
            report("server: console locked", bool(h.get("console_locked")), "passcode set" if h.get("console_locked")
                   else "CONSOLE_PASSCODE missing on the server")
            r = await http.client().post(f"{url}/twilio/callme-status?ref=x", data={"CallStatus": "x"}, timeout=10)
            report("server: Twilio signatures checked", r.status_code == 403, f"unsigned webhook got {r.status_code}")
        except Exception as e:
            report("server reachable", False, f"{repr(e)[:90]}")

    bad = [n for n, ok, _, needed in RESULTS if needed and not ok]
    print("\n" + ("Ready for Call me." if not bad else "Not ready: " + ", ".join(bad)))
    await http.close()
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

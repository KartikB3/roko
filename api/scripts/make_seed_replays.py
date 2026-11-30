"""Write the scripted demo replays shipped with the repo (web/public/replays).

Each script is a list of caller lines. They run through the real call flow, the rule-based
parser and the simulated bank and ticket systems, on a virtual clock that paces speech the
way a call would sound. The output is labelled as a scripted simulation everywhere it
appears; recorded calls (scripts/export_replay.py) replace or join them once keys are set.

    cd api && PYTHONPATH=.. python scripts/make_seed_replays.py
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

os.environ["GOVMOCK_DELAY_S"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import govmock.app as gov_app  # noqa: E402
from app.flow import IST, CallFlow  # noqa: E402
from app.govclient import GovClient  # noqa: E402
from app.models import Complaint  # noqa: E402
from app.nlu import rules  # noqa: E402
from app.templates import LANG_BCP47  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "web" / "public" / "replays"
BASE = datetime(2026, 11, 30, 18, 41, 0, tzinfo=IST)
LABEL = "Scripted simulation: computer-generated text run through the real call flow, not a recorded call"

# (caller line, English gloss for the officer, extra pause before speaking in seconds)
SCRIPTS = {
    "demo-hinglish": {
        "title": "Hinglish: ₹48,000 UPI fraud, bank-matched and filed",
        "summary": "Story in one breath, one safety question, one 'haan' on the bank's own record, spoken consent, filed.",
        "featured": True, "msisdn": "+919812345678",
        "lines": [
            ("Haan ji, bank wala ban ke call aaya tha, bola KYC update karna hai, OTP le liya aur mere SBI account se 48,000 kat gaye, aadha ghanta pehle.",
             "Yes, someone called pretending to be from the bank, said KYC needed updating, took the OTP, and ₹48,000 was taken from my SBI account half an hour ago.", 0.6),
            ("Nahi, ab call kat gaya hai.", "No, the call has ended now.", 0.4),
            ("Haan, wahi hai.", "Yes, that's the one.", 0.5),
            ("Haan, kar dijiye.", "Yes, please file it.", 0.4),
        ],
    },
    "demo-english": {
        "title": "English: Roko asks only for what is missing",
        "summary": "The caller leaves out the time and bank; Roko asks two short questions, then matches and files.",
        "msisdn": "+919876500011",
        "lines": [
            ("Someone called pretending to be from my bank and I lost fifty thousand rupees.", None, 0.6),
            ("No.", None, 0.3),
            ("About twenty minutes ago.", None, 0.4),
            ("HDFC Bank.", None, 0.3),
            ("Yes, that's it.", None, 0.4),
            ("Yes please.", None, 0.3),
        ],
    },
    "demo-marathi": {
        "title": "Marathi: the same call, answered in Marathi",
        "summary": "The caller speaks Marathi; every reply switches to Marathi.",
        "msisdn": "+919822000077",
        "lines": [
            ("माझ्या स्टेट बँक खात्यातून 25,000 रुपये गेले, दहा मिनिटांपूर्वी.",
             "₹25,000 went from my State Bank account ten minutes ago.", 0.6),
            ("नाही, आता कोणी फोन करत नाही.", "No, nobody is calling now.", 0.4),
            ("होय, बरोबर आहे.", "Yes, that's right.", 0.4),
            ("होय, नोंदवा.", "Yes, file it.", 0.3),
        ],
    },
    "demo-correction": {
        "title": "No bank match: UTR read back and one digit corrected",
        "summary": "The bank has no match yet, so Roko reads the UTR back in groups; the caller fixes only the last digit.",
        "msisdn": "+919800000099",
        "lines": [
            ("मेरे Kotak खाते से 12,000 रुपये कट गए, दस मिनट पहले।", "₹12,000 was taken from my Kotak account ten minutes ago.", 0.6),
            ("नहीं।", "No.", 0.3),
            ("चार एक दो सात आठ नौ शून्य तीन दो पांच छह एक", "4 1 2 7 8 9 0 3 2 5 6 1", 1.6),
            ("नहीं, आखिरी 7 है।", "No, the last one is 7.", 0.4),
            ("हाँ, सही है।", "Yes, correct.", 0.3),
            ("हाँ।", "Yes.", 0.3),
        ],
    },
    "demo-noise": {
        "title": "Bus noise: one detail asked again, nothing else repeated",
        "summary": "The bank name is lost in traffic noise; Roko asks for that one detail only.",
        "msisdn": "+919811122233",
        "lines": [
            ("Mere 20,000 rupaye kat gaye abhi abhi, bahut darr lag raha hai.", "₹20,000 was just taken, I'm very scared.", 0.6),
            ("Nahi.", "No.", 0.3),
            ("…ank… [traffic noise]", "(unclear)", 0.4),
            ("ICICI.", "ICICI.", 0.4),
            ("Haan.", "Yes.", 0.3),
            ("Haan ji.", "Yes.", 0.3),
        ],
    },
    "demo-otp": {
        "title": "OTP stop: Roko interrupts before a code is shared",
        "summary": "The caller starts reading out an OTP; Roko stops them and keeps it out of every log.",
        "msisdn": "+919833344455",
        "lines": [
            ("Mere Axis bank account se 9,500 kat gaye, 15 minute pehle.", "₹9,500 was taken from my Axis Bank account 15 minutes ago.", 0.6),
            ("Haan, woh abhi bhi message kar raha hai, OTP hai 4 8 2 9 1 7", "Yes, he is still messaging, the OTP is (removed)", 0.4),
            ("Nahi, ab nahi.", "No, not any more.", 0.5),
            ("Haan.", "Yes.", 0.3),
            ("Haan, darj kijiye.", "Yes, file it.", 0.3),
        ],
    },
    "demo-handoff": {
        "title": "Threat: handed to an officer at once",
        "summary": "Extortion is mentioned; Roko hands over immediately with the summary, so the caller repeats nothing.",
        "msisdn": "+919844455566",
        "lines": [
            ("Unhone 30,000 le liye aur ab dhamki de rahe hain ki video viral kar denge.",
             "They took ₹30,000 and are now threatening to make a video viral.", 0.6),
        ],
    },
}


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> datetime:
        return BASE + timedelta(seconds=self.t)


def speak_secs(text: str, lang: str) -> float:
    rate = 14.0 if lang == "en" else 12.5
    return round(max(0.9, len(text) / rate), 2)


async def run(call_id: str, spec: dict) -> dict:
    clock = Clock()
    events: list[dict] = []
    gov_app.now = clock.now            # the simulated systems share the virtual clock
    c = Complaint(call_id=call_id, channel="replay", language="hi", caller_msisdn=spec["msisdn"])
    seq = 0

    async def emit(kind: str, payload: dict) -> None:
        nonlocal seq
        evt = {"type": kind, "t": round(clock.t, 2), "seq": seq, **payload}
        seq += 1
        if kind == "say":
            evt.pop("speech", None)
            evt["browser_voice"] = True
            events.append(evt)
            clock.t += speak_secs(payload["text"], payload["lang"]) + 0.25
            return
        if kind == "ticket" and payload.get("status") == "submitting":
            events.append(evt)
            clock.t += 2.1             # the ticket system's response time
            return
        if kind == "match" and payload.get("status") == "searching":
            events.append(evt)
            clock.t += 0.7
            return
        events.append(evt)

    flow = CallFlow(c, GovClient(""), emit, now=clock.now)
    await emit("call_started", {"channel": "replay", "language": "hi", "started_at": BASE.isoformat(timespec="seconds"),
                                "stt": "scripted", "tts": "browser", "nlu": "rules", "msisdn": spec["msisdn"][:3] + "•••••" + spec["msisdn"][-4:]})
    clock.t += 0.8
    await flow.start()
    for text, gloss, pause in spec["lines"]:
        if flow.ended:
            break
        clock.t += pause + speak_secs(text, rules.detect_language(text))
        kind = rules.sensitive(text)
        shown = rules.redact(text) if kind else text
        lang = rules.detect_language(shown)
        cap = {"who": "caller", "text": shown, "source": "scripted", "language": lang, "redacted": bool(kind)}
        if "[traffic noise]" in text:
            cap["unclear"] = True
        await emit("caption", cap)
        if gloss and lang != "en":
            await emit("gloss", {"of": seq - 1, "text": gloss})
        clock.t += 1.1                 # speech-to-text and understanding
        nlu = rules.parse(shown if not kind else "", expecting=flow.expecting_for_nlu(), now=clock.now())
        if kind:
            nlu.sensitive = kind
        if "[traffic noise]" in text:
            nlu.intent, nlu.fields = "unclear", {}
        await emit("latency", {"stt_ms": None, "nlu_ms": 2, "nlu": "rules", "stt": "scripted"})
        await flow.on_utterance(shown, nlu)
    duration = round(clock.t, 1)
    metrics = {}
    for e in events:
        if e["type"] == "metric":
            metrics.update({k: v for k, v in e.items() if k in ("time_to_answer", "time_to_file", "reasks")})
    return {
        "call_id": call_id, "kind": "scripted", "label": LABEL, "title": spec["title"], "summary": spec["summary"],
        "channel": "replay", "language": LANG_BCP47.get(c.language, "hi-IN"), "duration": duration,
        "metrics": metrics, "events": events,
    }


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    index_path = OUT / "index.json"
    existing = json.loads(index_path.read_text(encoding="utf-8"))["replays"] if index_path.exists() else []
    recorded = [r for r in existing if r.get("kind") == "recorded"]
    items = []
    for call_id, spec in SCRIPTS.items():
        rep = await run(call_id, spec)
        d = OUT / call_id
        d.mkdir(exist_ok=True)
        (d / "replay.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        items.append({"id": call_id, "title": spec["title"], "summary": spec["summary"], "kind": "scripted",
                      "label": LABEL, "language": rep["language"], "duration": rep["duration"],
                      "metrics": rep["metrics"], "featured": spec.get("featured", False)})
        print(f"{call_id}: {rep['duration']}s, {len(rep['events'])} events, metrics {rep['metrics']}")
    index_path.write_text(json.dumps({"replays": recorded + items}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())

"""Write the v2 demo replays shipped with the repo (web/public/replays/v2-*).

Each case runs through the real help flow, office-call engine, guard and follow-up code,
in-process, with no keys: the person's lines are typed, and a scripted "office" answers the
call on the browser leg. Events are then paced on a virtual clock so the replay plays like
a call. These are the 10-second clips in the demo, and the offline fallback if the venue's
network fails. Labelled as scripted simulations everywhere they appear.

    cd api && python scripts/make_v2_replays.py
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_TTS_API_KEY", "WISPR_API_KEY", "TWILIO_ACCOUNT_SID",
          "TWILIO_AUTH_TOKEN", "CONSOLE_PASSCODE", "OFFICE_TEST_NUMBER", "FAMILY_TEST_NUMBER"):
    os.environ.pop(k, None)
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="roko-v2-replays-")
os.environ["GOVMOCK_DELAY_S"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app import access  # noqa: E402
from app import session as S  # noqa: E402
from app.bus import bus  # noqa: E402
from app.config import settings  # noqa: E402
from app.db import DB  # noqa: E402
from app.govclient import GovClient  # noqa: E402
from app.help import cases as C  # noqa: E402
from app.help import followup  # noqa: E402
from app.outcall.office import OFFICE_CALLS  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "web" / "public" / "replays"
LABEL = ("Scripted simulation: typed lines run through Roko's real help flow, office-call engine and guard. "
         "The office is played by a script, not a real office")
ASKS = {"O_ASK", "O_CLARIFY", "O_CLARIFY_WAGES", "O_REF_ASK", "O_WHO", "O_HELLO"}
QUIET = {"P_CALLING", "P_WAITING", "P_ANYTHING_ELSE"}

CASES = {
    "v2-is-this-real": {
        "title": "Is this real: a fake electricity SMS, checked with the real office",
        "summary": "A grandmother gets an MSEDCL disconnection SMS. Roko flags the number in the message, calls the "
                   "office's official number as an AI, hears 'no dues', and tells her it's a fraud.",
        "featured": True, "lang": "hi", "msisdn": "+919812300001",
        "person": [
            "Bijli wale ka message aaya hai, MSEDCL ke naam se, aaj raat 9:30 baje connection kat jayega, officer ko 98765 12345 pe call karo",
            "Consumer number 1700 1234 5678 hai",
            "Kamala",
            "Haan, call kar do",
        ],
        "office": [
            "Main check karta hoon. Is consumer number par koi bakaya nahi hai, aur MSEDCL personal number se aise message nahi bhejta, ye fraud hai",
            "Complaint number 4471 2093 hai",
        ],
    },
    "v2-wages": {
        "title": "They owe me: unpaid wages, chased to a free claim",
        "summary": "Roko calls the employer, notes the promise, calls again when the date passes, and drafts the "
                   "SAMADHAN claim when the employer refuses.",
        "lang": "hi", "msisdn": "+919812300002",
        "person": [
            "Maine do mahine kaam kiya, malik ne November ki 12,000 rupaye salary nahi di",
            "Sharma Construction",
            "98765 43210",
            "Ramesh",
            "Haan",
        ],
        "office": ["Haan haan, agle hafte de denge"],
        "followup": ["Abhi paise nahi hai, nahi denge"],
    },
    "v2-threat": {
        "title": "Being threatened: a fake 'digital arrest', family brought in",
        "summary": "A fake CBI officer is on a video call. Roko says no agency arrests by video call, tells her to "
                   "call 112 or 1930 herself, and calls her sister.",
        "lang": "hi", "msisdn": "+919812300003",
        "person": [
            "Ek CBI officer video call pe hai, bol raha hai digital arrest hai, jail bhejega",
            "Haan abhi bhi call pe hai",
            "Meri behen ko bulao, 98123 12345",
            "Sunita",
            "Haan",
        ],
        "office": ["Haan, main abhi usko call karti hoon"],
    },
}


def speak_secs(text: str, lang: str = "hi") -> float:
    rate = 14.0 if lang == "en" else 12.5
    return round(max(0.9, len(text or "") / rate), 2)


async def settle(q: asyncio.Queue, got: list, quiet: float = 0.25) -> None:
    """Collect bus events until nothing new arrives for `quiet` seconds."""
    while True:
        try:
            got.append(await asyncio.wait_for(q.get(), timeout=quiet))
        except asyncio.TimeoutError:
            return


async def play_office(oc_id: str, lines: list[str], q: asyncio.Queue, got: list) -> None:
    oc = OFFICE_CALLS[oc_id]
    await oc.answer()
    i = 0
    for _ in range(40):
        await settle(q, got)
        if oc.ended:
            return
        said = [e for e in got if e.get("type") == "office_say" and e.get("office_call_id") == oc_id]
        if said and said[-1].get("key") in ASKS and not getattr(oc, "_answered", None) == said[-1]["seq"]:
            oc._answered = said[-1]["seq"]
            text = lines[i] if i < len(lines) else ("Reference number nahi hai" if said[-1]["key"] == "O_REF_ASK" else lines[-1])
            i += 1
            await oc.on_text(text, source="scripted")


async def run(call_id: str, spec: dict) -> list[dict]:
    q = bus.subscribe()
    got: list[dict] = []
    sess = S.CallSession(call_id=call_id, channel="replay", language=spec["lang"], msisdn=spec["msisdn"],
                         stt_mode="text", tts_mode="browser", silence=False, flow_kind="help")
    await sess.start()
    lines = list(spec["person"])
    for _ in range(60):
        await settle(q, got)
        if sess.flow.ended:
            break
        mine = [e for e in got if e.get("call_id") == call_id]
        ring = next((e for e in reversed(mine) if e.get("type") == "office" and e.get("kind") == "office_ring"), None)
        if ring and not OFFICE_CALLS[ring["office_call_id"]].ended and OFFICE_CALLS[ring["office_call_id"]].state == "RINGING":
            await play_office(ring["office_call_id"], spec["office"], q, got)
            continue
        last = next((e for e in reversed(mine) if e.get("type") == "say"), None)
        if last and last.get("key") == "P_ANYTHING_ELSE":
            await sess.on_text("Nahi, bas" if spec["lang"] != "en" else "No, that's all", source="scripted")
            await settle(q, got)
            if not sess.flow.ended:
                await sess.hangup()
            break
        if last and last.get("key") not in QUIET and lines:
            await sess.on_text(lines.pop(0), source="scripted")
    await settle(q, got)
    if spec.get("followup"):
        case = sess.case
        await followup.advance(case, days=0)
        for _ in range(20):
            await settle(q, got)
            ringing = [oc for oc in OFFICE_CALLS.values() if oc.case.id == case.id and oc.state == "RINGING" and not oc.ended]
            if not ringing:
                break
            await play_office(ringing[0].id, spec["followup"], q, got)
        await settle(q, got, 0.5)
        got.append({"type": "case", "call_id": call_id, "case": C.get(case.id).public()})
    bus.unsubscribe(q)
    return pace(call_id, got, ended_at=sess.flow.ended)


def pace(call_id: str, got: list[dict], ended_at) -> list[dict]:
    """Keep this call's events, relay raw office events after the person's call ended, and
    put everything on a virtual clock that sounds like a call."""
    out: list[dict] = []
    t = 0.0
    person_ended = False
    for e in got:
        if e.get("call_id") != call_id:
            continue
        e = access.scrub({k: v for k, v in e.items() if k not in ("call_id", "audio")})
        typ = e["type"]
        if typ.startswith("office_"):
            if not person_ended:
                continue            # the live session already relayed it as type "office"
            e = {**e, "kind": typ, "type": "office"}
            typ = "office"
        if typ == "call_ended":
            person_ended = True
        kind = e.get("kind") if typ == "office" else None
        if typ == "caption" or kind == "office_heard":
            t += 0.7
            e["t"] = round(t, 2)
            t += speak_secs(e.get("text"), e.get("language") or e.get("lang") or "hi") + 0.9
        elif typ == "say" or kind == "office_say":
            e["t"] = round(t, 2)
            e["dur"] = speak_secs(e.get("text"), e.get("lang") or "hi")
            t += e["dur"] + 0.3
        elif kind == "office_ring":
            e["t"] = round(t, 2)
            t += 3.5
        elif typ == "case" and person_ended:
            t += 2.0
            e["t"] = round(t, 2)
        else:
            e["t"] = round(t, 2)
        out.append(e)
    for i, e in enumerate(out):
        e["seq"] = i
    return out


async def main() -> None:
    db = DB(settings.data_dir / "roko.db")
    gov = GovClient("")
    S.init(db, gov)
    followup.init(gov)
    OUT.mkdir(parents=True, exist_ok=True)
    index_path = OUT / "index.json"
    existing = json.loads(index_path.read_text(encoding="utf-8"))["replays"] if index_path.exists() else []
    keep = [r for r in existing if not r["id"].startswith("v2-")]
    items = []
    for call_id, spec in CASES.items():
        events = await run(call_id, spec)
        duration = round(events[-1]["t"] + 2, 1)
        rep = {"call_id": call_id, "kind": "scripted", "label": LABEL, "title": spec["title"], "summary": spec["summary"],
               "channel": "replay", "language": "hi-IN", "duration": duration, "metrics": {}, "flow": "help", "events": events}
        d = OUT / call_id
        d.mkdir(exist_ok=True)
        (d / "replay.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        items.append({"id": call_id, "title": spec["title"], "summary": spec["summary"], "kind": "scripted", "label": LABEL,
                      "language": "hi-IN", "duration": duration, "metrics": {}, "featured": spec.get("featured", False),
                      "flow": "help"})
        keys = [e.get("key") or e.get("kind") for e in events if e["type"] in ("say", "office")]
        print(f"{call_id}: {duration}s, {len(events)} events; {' '.join(k for k in keys if k)}")
    index_path.write_text(json.dumps({"replays": items + keep}, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())

"""Publish a recorded call as a static replay in web/public/replays (served by Vercel).

From a deployed voice server:
    python api/scripts/export_replay.py ph-1234567890 --api https://roko-voice-xxxx.a.run.app \
        --slug real-hinglish --title "Hinglish: ₹48,000 UPI fraud, bank-matched and filed" \
        --summary "A real phone call: story, one safety question, one 'haan', consent, filed."
From a local data folder (Docker volume or DATA_DIR):
    python api/scripts/export_replay.py web-ab12cd34ef --data ./data --slug real-browser --title "..."

Caller numbers are already masked in recorded events; this script checks again and refuses
to publish anything that still looks like a full phone number.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "web" / "public" / "replays"
PHONE = re.compile(r"(?<!\d)(?:\+91|91)?[6-9]\d{9}(?!\d)")


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("call_id")
    ap.add_argument("--api", help="base URL of the voice server")
    ap.add_argument("--data", help="local DATA_DIR holding calls/<id>/")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--summary", default="")
    ap.add_argument("--featured", action="store_true")
    a = ap.parse_args()

    dest = OUT / a.slug
    dest.mkdir(parents=True, exist_ok=True)
    if a.api:
        base = a.api.rstrip("/")
        rep = json.loads(fetch(f"{base}/api/calls/{a.call_id}/replay"))
        for e in rep["events"]:
            if e.get("clip"):
                (dest / e["clip"]).write_bytes(fetch(f"{base}/api/calls/{a.call_id}/clips/{e['clip']}"))
    elif a.data:
        src = Path(a.data) / "calls" / a.call_id
        rep = json.loads((src / "replay.json").read_text(encoding="utf-8"))
        for e in rep["events"]:
            if e.get("clip") and (src / e["clip"]).exists():
                shutil.copy(src / e["clip"], dest / e["clip"])
    else:
        raise SystemExit("give --api or --data")

    rep["events"] = [{k: v for k, v in e.items() if k not in ("token", "call_token", "case_token")} for e in rep["events"]]
    for e in rep["events"]:
        if isinstance(e.get("join"), str):
            e["join"] = None
    text = json.dumps(rep, ensure_ascii=False)
    if PHONE.search(text):
        raise SystemExit("refusing to publish: a full phone number is still in this replay")
    if "token=" in text or '"token"' in text:
        raise SystemExit("refusing to publish: a signed token is still in this replay")
    rep.update({"call_id": a.slug, "title": a.title, "summary": a.summary})
    (dest / "replay.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")

    metrics = {}
    for e in rep["events"]:
        if e["type"] == "metric":
            metrics.update({k: v for k, v in e.items() if k in ("time_to_answer", "time_to_file", "reasks")})
    index_path = OUT / "index.json"
    items = json.loads(index_path.read_text(encoding="utf-8"))["replays"] if index_path.exists() else []
    items = [i for i in items if i["id"] != a.slug]
    if a.featured:
        for i in items:
            i["featured"] = False
    items.insert(0, {"id": a.slug, "title": a.title, "summary": a.summary, "kind": "recorded", "label": rep["label"],
                     "language": rep["language"], "duration": rep["duration"], "metrics": metrics, "featured": a.featured})
    index_path.write_text(json.dumps({"replays": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"published {a.slug}: {rep['duration']}s, {len(rep['events'])} events -> {dest}")


if __name__ == "__main__":
    main()

"""Shared scam memory: what one person's check saw helps the next person.

Every check records the links, phone numbers and UPI IDs it found and the rules' verdict.
The next check of the same thing hears "seen in 4 scam messages from 3 other people this
week". Built so it can't be turned into a weapon:

- Only the rules' own "scam" verdicts count, and only once per person per day.
- The person checking is never counted for their own message.
- It can raise a warning (amber), never a red flag: nobody can get a real business
  "convicted" by pasting fake texts about its number.
- Official domains (an organisation's own, .bank.in, .gov.in, .nic.in), directory numbers
  and SMS sender IDs are never recorded at all.
- Phone numbers and UPI IDs are stored as keyed hashes and shown masked; domains are public.
- Counts start at zero and come only from real checks. Data sits in DATA_DIR (on Cloud Run,
  /tmp: a redeploy starts it again).
"""
from __future__ import annotations

import hashlib
import hmac
import sqlite3
import threading
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from .. import directory
from ..config import settings
from .rules import SHORTENERS, Check, Found, _indian_mobile, official_for

_lock = threading.Lock()
_conn: Optional[sqlite3.Connection] = None
_path: Optional[Path] = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS sightings (kind TEXT, key TEXT, shown TEXT, visitor TEXT, day TEXT, verdict TEXT,
                                      PRIMARY KEY (kind, key, visitor, day));
CREATE TABLE IF NOT EXISTS checks (day TEXT, source TEXT, verdict TEXT, n INTEGER, PRIMARY KEY (day, source, verdict));
"""


def _db() -> sqlite3.Connection:
    global _conn, _path
    p = settings.data_dir / "memory.db"
    if _conn is None or _path != p:
        p.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(p, check_same_thread=False)
        _conn.executescript(SCHEMA)
        _path = p
    return _conn


def _h(value: str) -> str:
    return hmac.new(settings.access_secret.encode(), value.encode(), hashlib.sha256).hexdigest()[:20]


def _mask_phone(d: str) -> str:
    d = d[-10:]
    return f"{d[:2]}••••••{d[-2:]}"


def _official_numbers() -> set[str]:
    out = set()
    for e in directory.entries():
        for n in e.get("numbers") or []:
            out.add("".join(ch for ch in n.get("dial", "") if ch.isdigit())[-10:])
    return out


def items(f: Found) -> list[tuple[str, str, str]]:
    """(kind, key, shown) for everything in a message worth remembering. Official things are left out."""
    out: list[tuple[str, str, str]] = []
    for l in f.links:
        d = l["domain"]
        if official_for(d) or d in SHORTENERS or l["tld"] in ("bank.in", "gov.in", "nic.in"):
            continue
        out.append(("domain", d, d))
    official = _official_numbers()
    phones = list(f.phones) + [p for p in (f.sender_phone, f.caller) if p]
    for p in dict.fromkeys(phones):
        foreign = len(p) > 10 and not p.startswith(("0", "1", "91"))     # not toll-free, landline or +91
        if p[-10:] not in official and (_indian_mobile(p) or foreign):
            out.append(("phone", _h(p[-10:]), _mask_phone(p)))
    for u in f.upi:
        name, _, handle = u.partition("@")
        out.append(("upi", _h(u.lower()), f"{name[:2]}•••@{handle}"))
    return list(dict.fromkeys(out))


def seen(f: Found, visitor: str, days: int = 7) -> list[Check]:
    """Ambers for things other people's checks already called scams."""
    since = (date.today() - timedelta(days=days)).isoformat()
    me = _h("v:" + visitor)
    out = []
    with _lock:
        c = _db()
        for kind, key, shown in items(f):
            people, = c.execute("SELECT COUNT(DISTINCT visitor) FROM sightings WHERE kind=? AND key=? AND verdict='scam' "
                                "AND day>=? AND visitor<>?", (kind, key, since, me)).fetchone()
            if people >= settings.memory_min_people:
                what = {"domain": "This link", "phone": "This number", "upi": "This UPI ID"}[kind]
                out.append(Check("community", f"Seen before: {shown}", "warn",
                                 f"{what} was in scam messages checked by {people} other people this week.",
                                 weight=1, data={"people": people, "kind": kind}))
    return out


def record(f: Found, verdict: str, visitor: str, source: str) -> None:
    today = date.today().isoformat()
    me = _h("v:" + visitor)
    with _lock:
        c = _db()
        for kind, key, shown in items(f):
            c.execute("INSERT INTO sightings VALUES (?,?,?,?,?,?) ON CONFLICT (kind, key, visitor, day) DO UPDATE SET "
                      "verdict = CASE WHEN excluded.verdict='scam' THEN 'scam' ELSE sightings.verdict END",
                      (kind, key, shown, me, today, verdict))
        c.execute("INSERT INTO checks VALUES (?,?,?,1) ON CONFLICT (day, source, verdict) DO UPDATE SET n = n + 1",
                  (today, source, verdict))
        c.commit()


def stats(days: int = 7) -> dict:
    """For /proof: how many checks, how many scams, and the links most often flagged. No personal data."""
    since = (date.today() - timedelta(days=days)).isoformat()
    today = date.today().isoformat()
    with _lock:
        c = _db()
        by = {}
        for day, source, verdict, n in c.execute("SELECT day, source, verdict, n FROM checks WHERE day>=?", (since,)):
            key = "today" if day == today else "earlier"
            by.setdefault(key, {}).setdefault(verdict, 0)
            by[key][verdict] += n
        sources = dict(c.execute("SELECT source, SUM(n) FROM checks WHERE day>=? GROUP BY source", (since,)).fetchall())
        top = c.execute("SELECT shown, COUNT(DISTINCT visitor) AS people FROM sightings WHERE kind='domain' AND verdict='scam' "
                        "AND day>=? GROUP BY key ORDER BY people DESC, shown LIMIT 10", (since,)).fetchall()
        numbers, = c.execute("SELECT COUNT(DISTINCT key) FROM sightings WHERE kind='phone' AND verdict='scam' AND day>=?",
                             (since,)).fetchone()
    week = {}
    for part in by.values():
        for k, n in part.items():
            week[k] = week.get(k, 0) + n
    return {"today": by.get("today", {}), "week": week, "by_source": sources,
            "top_scam_links": [{"domain": d, "people": p} for d, p in top], "scam_numbers_week": numbers,
            "note": "Counts come only from checks run on Roko since the server last started; nothing is seeded."}

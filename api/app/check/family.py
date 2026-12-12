"""Family alert: when Roko catches a scam aimed at you, it rings one family member you chose.

- You save one number. That person proves it's their phone with a one-time code (judges can
  use the judge code), so Roko can never be pointed at a stranger.
- Only a "scam" verdict rings them; "suspicious" doesn't. Once per scam, at most
  FAMILY_ALERTS_PER_DAY a day, each a short Twilio call with a 90 s limit, reserved
  against the same daily phone budget as every other call.
- The person is told every time ("I'm letting your son know too").
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import threading
from datetime import date
from typing import Optional

from ..config import settings
from . import memory

log = logging.getLogger("roko.family")
_lock = threading.Lock()
_tasks: set[asyncio.Task] = set()

SCHEMA = """
CREATE TABLE IF NOT EXISTS family (owner TEXT PRIMARY KEY, phone TEXT, relation TEXT, owner_name TEXT, lang TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS family_alerts (owner TEXT, day TEXT, what TEXT, PRIMARY KEY (owner, day, what));
CREATE TABLE IF NOT EXISTS family_links (phone_owner TEXT PRIMARY KEY, visitor_owner TEXT);
"""

RELATIONS = ("son", "daughter", "wife", "husband", "mother", "father", "brother", "sister", "friend", "family")


def _db():
    c = memory._db()
    c.executescript(SCHEMA)
    return c


def owner_key(who: str) -> str:
    return memory._h("owner:" + who)


def clean_name(name: str) -> str:
    return re.sub(r"[^\w\s.'-]", "", name or "", flags=re.UNICODE).strip()[:30]


def save(who: str, phone: str, relation: str, owner_name: str, lang: str) -> None:
    with _lock:
        c = _db()
        c.execute("INSERT OR REPLACE INTO family VALUES (?,?,?,?,?,?)",
                  (owner_key(who), "".join(ch for ch in phone if ch.isdigit())[-10:], relation if relation in RELATIONS else "family", clean_name(owner_name),
                   lang, date.today().isoformat()))
        c.commit()


def link_phone(msisdn: str, visitor_id: str) -> None:
    """A Call me from this browser: the phone call may use the family saved on this browser."""
    if not (msisdn and visitor_id):
        return
    with _lock:
        c = _db()
        c.execute("INSERT OR REPLACE INTO family_links VALUES (?,?)", (owner_key("p:" + msisdn[-10:]), owner_key("v:" + visitor_id[:64])))
        c.commit()


def get(who: str) -> Optional[dict]:
    key = owner_key(who if not who.startswith("p:") else "p:" + who[2:][-10:])
    with _lock:
        c = _db()
        row = c.execute("SELECT phone, relation, owner_name, lang FROM family WHERE owner=?", (key,)).fetchone()
        if not row and who.startswith("p:"):
            ln = c.execute("SELECT visitor_owner FROM family_links WHERE phone_owner=?", (key,)).fetchone()
            if ln:
                row = c.execute("SELECT phone, relation, owner_name, lang FROM family WHERE owner=?", (ln[0],)).fetchone()
    if not row:
        return None
    return {"phone": row[0], "relation": row[1], "owner_name": row[2], "lang": row[3]}


def remove(who: str) -> None:
    with _lock:
        c = _db()
        c.execute("DELETE FROM family WHERE owner=?", (owner_key(who),))
        c.commit()


def public(g: Optional[dict]) -> Optional[dict]:
    if not g:
        return None
    p = g["phone"]
    return {"relation": g["relation"], "phone": f"{p[:2]}••••••{p[-2:]}", "owner_name": g["owner_name"]}


def _claim(who: str, what: str) -> bool:
    """True if this scam may still ring the family today (not already, and under the daily cap)."""
    today = date.today().isoformat()
    with _lock:
        c = _db()
        n, = c.execute("SELECT COUNT(*) FROM family_alerts WHERE owner=? AND day=?", (owner_key(who), today)).fetchone()
        if n >= settings.family_alerts_per_day:
            return False
        try:
            c.execute("INSERT INTO family_alerts VALUES (?,?,?)", (owner_key(who), today, what))
        except Exception:      # the same scam already rang them today
            return False
        c.commit()
    return True


def alert_text(g: dict, brand: Optional[str], reason: str, key: str = "FAMILY_ALERT") -> str:
    from ..help import lines as L
    lang = g["lang"]
    name = g["owner_name"] or L.line("FAMILY_SOMEONE", lang)
    who = brand or L.line("FAMILY_A_COMPANY", lang)
    return L.line(key, lang, name=name, brand=who, reason=reason)


async def maybe_alert(who: str, report, reason: str, key: str = "FAMILY_ALERT") -> Optional[dict]:
    """Ring the saved family member about a scam verdict. Returns what to tell the person, or None."""
    if report.verdict != "scam":
        return None
    g = get(who)
    if not g:
        return None
    if not (settings.twilio_account_sid and settings.twilio_number):
        return {"relation": g["relation"], "status": "no_phone_line"}
    what = hashlib.sha1("|".join(sorted(c.id + c.label for c in report.checks if c.status == "fail")).encode()).hexdigest()[:12]
    if not _claim(who, what):
        return {"relation": g["relation"], "status": "already_told_or_limit"}
    from ..check.rules import BRANDS
    brand = BRANDS[report.brand]["name"] if report.brand else None
    text = alert_text(g, brand, reason, key)
    from ..outcall import dialer

    async def ring():
        try:
            await dialer.twilio_say_call("+91" + g["phone"][-10:], text, g["lang"])
        except Exception:
            log.exception("family alert call failed")
    t = asyncio.create_task(ring())
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return {"relation": g["relation"], "status": "calling"}

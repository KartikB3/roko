"""A case: one person's problem, from the first call to the last follow-up.

A case outlives the call that opened it. It holds what Roko was allowed to say (the plan the
person approved), every call Roko placed with its verdict, and the follow-up ladder with the
next date. A demo clock offset lets a judge press "7 days later" and watch the follow-up run.
"""
from __future__ import annotations

import json
import re
import secrets
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional

from ..db import DB, IST
from ..models import mask_msisdn

_db: Optional[DB] = None
CASES: dict[str, "Case"] = {}


def calls_live(case: "Case", office: bool = True) -> bool:
    """Whether this case's calls go to real numbers. Live mode alone isn't enough: the session must be
    trusted (Call me after a one-time code, or the judge code: "all"; a call into Roko's number:
    "offices", the checked directory only), and a scripted demo never dials anyone real."""
    from ..config import settings
    if settings.outcall_mode != "live" or case.details.get("scripted") or case.details.get("demo_office_phone") \
            or case.details.get("office_browser"):
        return False   # a scripted demo, or a second phone the judge gave to play the office
    trust = case.details.get("live")
    return trust == "all" or (trust == "offices" and office)


def init(db: DB) -> None:
    global _db
    _db = db
    db.conn.execute("CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY, updated TEXT, data TEXT)")
    db.conn.execute("CREATE TABLE IF NOT EXISTS outcalls (day TEXT, number TEXT, calls INTEGER, PRIMARY KEY (day, number))")
    db.conn.execute("CREATE TABLE IF NOT EXISTS wanted (name TEXT PRIMARY KEY, kind TEXT, first TEXT, last TEXT, asks INTEGER)")


def now_ist() -> datetime:
    return datetime.now(IST)


@dataclass
class Plan:
    purpose: str                    # verify | wages | family
    qkind: str                      # see help/lines.py QUESTIONS
    office_id: Optional[str]        # directory entry, or None for the person's own contact
    office_name: str
    number_display: str
    dial: Optional[str]             # what a phone leg would dial
    source: Optional[str] = None    # where the number was read
    checked: Optional[str] = None
    first_name: str = ""
    facts: dict = field(default_factory=dict)   # only these details may be said on the call
    question_en: str = ""          # what Roko asks, in English (also the gloss)
    question_hi: str = ""          # what Roko asks an office that speaks Hindi
    question_local: str = ""       # the same question in the person's language, for the approval
    person_lang: str = "hi"
    approved_at: Optional[str] = None
    menu: bool = False              # a company line that answers with a phone menu first (banks, shops, telecoms)

    def approved_digits(self) -> set[str]:
        out = set()
        for k, v in self.facts.items():
            if isinstance(v, (int, float)):
                out.add(str(int(v)))
            elif isinstance(v, str) and any(ch.isdigit() for ch in v):
                out.add("".join(ch for ch in v if ch.isdigit()))
        return out


@dataclass
class Case:
    id: str
    call_id: Optional[str]
    situation: str = "unknown"       # is_this_real | money_gone | owe_me | threatened | unknown
    language: str = "hi"
    status: str = "intake"           # intake | awaiting_approval | calling | answered | chasing | closed
    msisdn: Optional[str] = None
    details: dict = field(default_factory=dict)
    plan: Optional[Plan] = None
    calls: list[dict] = field(default_factory=list)   # office calls, newest last
    verdict: Optional[dict] = None
    ladder_step: int = 0
    next_action_at: Optional[str] = None
    clock_offset_days: int = 0
    claim_draft: Optional[str] = None
    timeline: list[dict] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: now_ist().isoformat(timespec="seconds"))

    def now(self) -> datetime:
        return now_ist() + timedelta(days=self.clock_offset_days)

    def log(self, text: str) -> None:
        self.timeline.append({"at": self.now().isoformat(timespec="minutes"), "text": text})

    def public(self) -> dict[str, Any]:
        d = asdict(self)
        d["msisdn"] = mask_msisdn(self.msisdn)
        # Phone numbers of people (family, employer, the demo's second phone) stay masked.
        # The number in a scam message is shown: it is the scammer's, and it's the warning.
        d["details"] = {k: (mask_msisdn(v) if isinstance(v, str) and "phone" in k else v)
                        for k, v in (self.details or {}).items()}
        if self.plan:
            d["plan"]["dial"] = None          # the page shows the display number only
        return d


def new_case(call_id: Optional[str], language: str, msisdn: Optional[str]) -> Case:
    c = Case(id="case-" + secrets.token_hex(4), call_id=call_id, language=language, msisdn=msisdn)
    c.log("Case opened")
    CASES[c.id] = c
    save(c)
    return c


def save(c: Case) -> None:
    if _db is None:
        return
    try:
        _db._x("INSERT OR REPLACE INTO cases (id, updated, data) VALUES (?,?,?)",
               (c.id, now_ist().isoformat(timespec="seconds"), json.dumps(asdict(c), ensure_ascii=False)))
    except Exception:
        pass


def get(case_id: str) -> Optional[Case]:
    if case_id in CASES:
        return CASES[case_id]
    if _db is None:
        return None
    r = _db._x("SELECT data FROM cases WHERE id=?", (case_id,)).fetchone()
    if not r:
        return None
    d = json.loads(r[0])
    plan = Plan(**d.pop("plan")) if d.get("plan") else None
    c = Case(**{k: v for k, v in d.items() if k in Case.__dataclass_fields__})
    c.plan = plan
    CASES[c.id] = c
    return c


def recent(limit: int = 30) -> list[dict]:
    if _db is None:
        return [c.public() for c in list(CASES.values())[-limit:]]
    rows = _db._x("SELECT data FROM cases ORDER BY updated DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for (data,) in rows:
        d = json.loads(data)
        out.append({"id": d["id"], "situation": d["situation"], "status": d["status"], "created_at": d["created_at"],
                    "office": (d.get("plan") or {}).get("office_name"), "verdict": (d.get("verdict") or {}).get("answer")})
    return out


def count_outcall(number: str, day: str) -> int:
    if _db is None:
        return 0
    r = _db._x("SELECT calls FROM outcalls WHERE day=? AND number=?", (day, number)).fetchone()
    return int(r[0]) if r else 0


def add_outcall(number: str, day: str) -> None:
    if _db is None:
        return
    _db._x("INSERT INTO outcalls (day, number, calls) VALUES (?, ?, 1) "
           "ON CONFLICT(day, number) DO UPDATE SET calls = calls + 1", (day, number))


# ---------- organisations people asked about that the checked list doesn't have ----------

_NOISE = re.compile(r"\b(kisi|koi|ka|ki|ke|hai|tha|wale|wala|waale|se|message|msg|sms|aaya|from|the|a|an|is|it|was|by|"
                    r"called|naam|nam|company|bank)\b", re.I)


def wanted_name(text: str) -> str:
    """The organisation's name, from what the person said: no digits, no filler words."""
    t = re.sub(r"[\d@+#]", " ", text or "")
    t = _NOISE.sub(" ", t)
    t = re.sub(r"[^\w\s&.-]", " ", t)
    return " ".join(t.split())[:60].strip(" .-")


def add_wanted(text: str, kind: Optional[str]) -> Optional[str]:
    name = wanted_name(text)
    if _db is None or len(name) < 3:
        return None
    at = now_ist().isoformat(timespec="minutes")
    _db._x("INSERT INTO wanted (name, kind, first, last, asks) VALUES (?, ?, ?, ?, 1) "
           "ON CONFLICT(name) DO UPDATE SET asks = asks + 1, last = excluded.last", (name.lower(), kind, at, at))
    return name


def wanted(limit: int = 50) -> list[dict]:
    if _db is None:
        return []
    rows = _db._x("SELECT name, kind, first, last, asks FROM wanted ORDER BY asks DESC, last DESC LIMIT ?", (limit,)).fetchall()
    return [dict(zip(["name", "kind", "first", "last", "asks"], r)) for r in rows]


def wanted_count() -> int:
    if _db is None:
        return 0
    return int(_db._x("SELECT COUNT(*) FROM wanted").fetchone()[0])

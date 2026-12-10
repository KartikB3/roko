"""Proof from real use: counts from the server's own records, for the /proof page.

Only totals and failure reasons leave this module. No names, numbers, stories or
transcripts: an office call is named by its office (a public organisation), and calls to an
employer or family member only by that role.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from .db import DB

USABLE = {"yes", "no", "need_person", "promised", "refused", "paid"}
ROLE = {"wages": "employer", "family": "family member"}


def _pct(n: int, d: int) -> Optional[int]:
    return round(100 * n / d) if d else None


def _q(xs: list[float], q: float) -> Optional[int]:
    if not xs:
        return None
    xs = sorted(xs)
    return int(xs[min(len(xs) - 1, int(q * len(xs)))])


def reply_times(events: list[dict]) -> list[float]:
    """Milliseconds from the end of the caller's speech to Roko's voice being ready:
    speech-to-text, understanding, the decision and voice synthesis."""
    out, pending, stt = [], None, 0
    for e in events:
        t = e.get("type")
        if t == "caption" and e.get("who", "caller") == "caller" and not e.get("unclear"):
            pending, stt = e.get("t"), 0
        elif t == "latency" and pending is not None:
            stt = e.get("stt_ms") or 0
        elif t == "say" and pending is not None:
            out.append(stt + max(0.0, (e.get("t", pending) - pending)) * 1000)
            pending = None
    return out


def compute(db: DB, since: Optional[str] = None) -> dict[str, Any]:
    since = since or "0000"
    calls = db._x("SELECT id, channel, started_at, end_reason FROM calls WHERE started_at >= ? AND channel != 'replay' "
                  "ORDER BY started_at", (since,)).fetchall()
    case_rows = db._x("SELECT data FROM cases").fetchall()
    cases = [json.loads(r[0]) for r in case_rows]
    cases = [c for c in cases if (c.get("created_at") or "") >= since]
    help_ids = {c.get("call_id") for c in cases}

    reply_all, reply_phone = [], []
    ends: dict[str, int] = {}
    failures: list[dict] = []
    for cid, channel, started, reason in calls:
        ends[reason or "in_progress"] = ends.get(reason or "in_progress", 0) + 1
        rt = reply_times(db.events(cid))
        reply_all += rt
        if channel == "phone":
            reply_phone += rt
        if reason in ("silence", "unclear", "time_limit"):
            failures.append({"at": started, "what": "Call ended without a result", "why": reason.replace("_", " ")})

    office = {"placed": 0, "answered": 0, "usable": 0, "unclear": 0, "no_answer": 0, "phone": 0, "browser": 0,
              "joined": 0, "blocked_lines": 0}
    verdicts: dict[str, int] = {}
    situations: dict[str, int] = {}
    for c in cases:
        if c.get("situation"):
            situations[c["situation"]] = situations.get(c["situation"], 0) + 1
        for line in c.get("timeline", []):
            if line.get("text", "").startswith("Call not placed"):
                failures.append({"at": line.get("at"), "what": "Call not placed", "why": line["text"][len("Call not placed"):].strip(" ()")})
            if line.get("text", "").startswith("Joined the person"):
                office["joined"] += 1
        for oc in c.get("calls", []):
            office["placed"] += 1
            leg = oc.get("leg") or "browser"
            office[leg] = office.get(leg, 0) + 1
            office["blocked_lines"] += int(oc.get("blocked") or 0)
            v = oc.get("verdict") or {}
            a = v.get("answer") or "unclear"
            verdicts[a] = verdicts.get(a, 0) + 1
            if any(t.get("who") == "office" for t in oc.get("transcript", [])):
                office["answered"] += 1
            who = ROLE.get(oc.get("purpose") or "", oc.get("office") or "office")
            if a in USABLE:
                office["usable"] += 1
            elif a == "no_answer":
                office["no_answer"] += 1
                failures.append({"at": v.get("at"), "what": f"Call to {who}: no answer", "why": leg})
            else:
                office["unclear"] += 1
                failures.append({"at": v.get("at"), "what": f"Call to {who}: no clear answer",
                                 "why": (v.get("reason") or "unclear").replace("_", " ") + f", {leg}"})

    failures = sorted([f for f in failures if f.get("at")], key=lambda f: f["at"], reverse=True)[:40]
    return {
        "since": None if since == "0000" else since,
        "calls": {"total": len(calls), "phone": sum(1 for c in calls if c[1] == "phone"),
                  "web": sum(1 for c in calls if c[1] == "web"),
                  "help": sum(1 for c in calls if c[0] in help_ids), "ends": ends},
        "situations": situations,
        "office": office | {"answered_pct": _pct(office["answered"], office["placed"]),
                            "usable_pct": _pct(office["usable"], office["answered"])},
        "verdicts": verdicts,
        "reply_ms": {"n": len(reply_all), "median": _q(reply_all, 0.5), "p90": _q(reply_all, 0.9),
                     "phone_n": len(reply_phone), "phone_median": _q(reply_phone, 0.5)},
        "failures": failures,
        "note": "Counted from the server's own records. Browser calls use typed or browser speech; "
                "phone calls go through real speech-to-text and voice. No names, numbers or stories are shown.",
    }

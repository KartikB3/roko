"""Fixed quotas for everything that costs Twilio money.

Four locks. Each one alone stops a runaway:

1. Time limit on every call. Each call Roko places carries Twilio's TimeLimit, so Twilio itself
   ends it at that length, even if this server crashes, a WebSocket hangs, or two people who
   were joined keep talking.
2. Daily money cap, reserved up front. Before a call is placed, its worst case (its time limit
   at the highest per-minute rate) is reserved against TWILIO_DAILY_CAP_USD. When Twilio reports
   the real length, the reservation becomes the real cost. A call that could take the day past
   the cap is never placed.
3. Daily call count: TWILIO_CALLS_PER_DAY, every kind of call and code counted.
4. Balance floor. Before each call the Twilio balance is read (cached a minute); below
   TWILIO_BALANCE_FLOOR_USD nothing is placed. This lock lives at Twilio, so a server restart
   (which clears this server's own counts) can't get past it.

Outside the code: auto-recharge is off, so the Twilio balance itself is the last cap.
"""
from __future__ import annotations

import logging
import math
import time
from typing import Optional

from . import http
from .config import settings

log = logging.getLogger("roko.phonebudget")

# USD a minute for one leg, worst case: India mobile 0.0496 + audio stream 0.004 + conference
# 0.0018 + answering-machine detection spread over a short call. Rounded up.
RATE = 0.06
# Fixed costs that aren't per minute: a one-time code (Verify fee + a short call or SMS).
FIXED = {"otp": 0.15}

_db = None
_balance: tuple[float, Optional[float]] = (0.0, None)   # (read at, USD)


class OverBudget(Exception):
    def __init__(self, reason: str, message: str):
        super().__init__(reason)
        self.reason, self.message = reason, message


def init(db) -> None:
    global _db
    _db = db
    db.conn.execute("CREATE TABLE IF NOT EXISTS phone_spend (id TEXT PRIMARY KEY, day TEXT, kind TEXT, "
                    "reserved REAL, actual REAL, at REAL)")


def limit_s(kind: str) -> int:
    """The longest a call of this kind may last, in seconds (sent to Twilio as TimeLimit)."""
    return {
        "callme": settings.max_call_seconds + 60,       # the person's call, incl. a joined or handed-over part
        "office": settings.office_call_seconds + 30,    # an office, employer or family call
        "callback": 90,                                 # reading the answer back
        "inbound": settings.max_call_seconds + 60,
    }.get(kind, 120)


def worst_case(kind: str) -> float:
    if kind in FIXED:
        return FIXED[kind]
    return round(math.ceil(limit_s(kind) / 60) * RATE, 4)


def _day() -> str:
    return time.strftime("%Y-%m-%d")


def today() -> dict:
    if _db is None:
        return {"spent": 0.0, "reserved": 0.0, "calls": 0}
    rows = _db._x("SELECT reserved, actual FROM phone_spend WHERE day = ?", (_day(),)).fetchall()
    spent = sum(a for _, a in rows if a is not None)
    held = sum(r for r, a in rows if a is None)
    return {"spent": round(spent, 4), "reserved": round(held, 4), "calls": len(rows),
            "cap": settings.twilio_daily_cap_usd, "calls_cap": settings.twilio_calls_per_day,
            "balance": _balance[1], "floor": settings.twilio_balance_floor_usd}


async def balance() -> Optional[float]:
    """The Twilio balance in USD, read at most once a minute. None if it can't be read."""
    global _balance
    if time.time() - _balance[0] < 60 and _balance[1] is not None:
        return _balance[1]
    try:
        r = await http.client().get(
            f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Balance.json",
            auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=8)
        r.raise_for_status()
        _balance = (time.time(), float(r.json().get("balance")))
    except Exception as e:
        log.warning("couldn't read the Twilio balance: %r", e)
        _balance = (time.time(), None)
    return _balance[1]


async def reserve(kind: str, ref: str) -> None:
    """Hold this call's worst case against today's cap, or raise OverBudget. Call before dialling."""
    t = today()
    cost = worst_case(kind)
    if t["calls"] >= settings.twilio_calls_per_day:
        raise OverBudget("call_count", "Today's call limit for the phone line is reached.")
    if t["spent"] + t["reserved"] + cost > settings.twilio_daily_cap_usd:
        raise OverBudget("daily_cap", "Today's phone budget is used up.")
    b = await balance() if settings.has_twilio else None
    if b is None and settings.twilio_balance_required:
        raise OverBudget("balance_unknown", "The phone line's balance can't be checked right now.")
    if b is not None and b - cost < settings.twilio_balance_floor_usd:
        raise OverBudget("balance_floor", "The phone line's balance is too low.")
    if _db is not None:
        _db._x("INSERT OR REPLACE INTO phone_spend (id, day, kind, reserved, actual, at) VALUES (?, ?, ?, ?, NULL, ?)",
               (ref, _day(), kind, cost, time.time()))


def settle(ref: str, seconds: int | float | str | None) -> None:
    """Twilio reported the call's length: replace the reservation with the real cost
    (per started minute, at the worst-case rate)."""
    if _db is None or seconds in (None, ""):
        return
    try:
        secs = max(0.0, float(seconds))
    except (TypeError, ValueError):
        return
    _db._x("UPDATE phone_spend SET actual = ? WHERE id = ? AND kind != 'otp'",
           (round(math.ceil(secs / 60) * RATE, 4), ref))


def release(ref: str) -> None:
    """The call was never placed (Twilio refused it): free its reservation."""
    if _db is not None:
        _db._x("UPDATE phone_spend SET actual = 0 WHERE id = ? AND actual IS NULL", (ref,))

"""Cost guard for the public live link: calls per visitor per day, a daily spend cap, and
a maximum call length. Past a limit, the site offers the recorded calls instead."""
from __future__ import annotations

import hashlib
from typing import Optional

from .config import settings
from .db import DB, today


def visitor_key(ip: Optional[str], visitor_id: Optional[str]) -> str:
    raw = f"{ip or ''}|{today()}"
    ip_key = hashlib.sha256(raw.encode()).hexdigest()[:16]
    return f"{ip_key}:{(visitor_id or '')[:40]}"


class Guard:
    def __init__(self, db: DB):
        self.db = db

    def check(self, ip: Optional[str], visitor_id: Optional[str], paid: bool) -> tuple[bool, Optional[str]]:
        if not paid:
            return True, None   # no-key mode costs nothing
        if self.db.spend_today() >= settings.daily_spend_cap_usd:
            return False, "daily_spend_cap"
        ip_key, vid = visitor_key(ip, visitor_id).split(":", 1)
        limit = settings.calls_per_visitor_per_day
        if self.db.visitor_calls("ip:" + ip_key) >= limit or (vid and self.db.visitor_calls("v:" + vid) >= limit):
            return False, "visitor_daily_limit"
        return True, None

    def record(self, ip: Optional[str], visitor_id: Optional[str]) -> None:
        ip_key, vid = visitor_key(ip, visitor_id).split(":", 1)
        self.db.add_visitor_call("ip:" + ip_key)
        if vid:
            self.db.add_visitor_call("v:" + vid)

    def calls_left(self, ip: Optional[str], visitor_id: Optional[str]) -> int:
        ip_key, vid = visitor_key(ip, visitor_id).split(":", 1)
        used = max(self.db.visitor_calls("ip:" + ip_key), self.db.visitor_calls("v:" + vid) if vid else 0)
        return max(0, settings.calls_per_visitor_per_day - used)

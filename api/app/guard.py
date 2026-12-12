"""Cost guard for the public live link: calls per browser per day, a looser limit per IP
(a venue's Wi-Fi is one IP for everyone), a daily spend cap, and a maximum call length.
A judge code lifts the per-browser and per-IP limits but never the spend cap. Past a limit,
the site offers the recorded calls instead."""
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

    def check(self, ip: Optional[str], visitor_id: Optional[str], paid: bool,
              judge: bool = False) -> tuple[bool, Optional[str]]:
        if not paid:
            return True, None   # no-key mode costs nothing
        if self.db.spend_today() >= settings.daily_spend_cap_usd:
            return False, "daily_spend_cap"
        if judge:
            return True, None
        ip_key, vid = visitor_key(ip, visitor_id).split(":", 1)
        if self.db.visitor_calls("ip:" + ip_key) >= settings.calls_per_ip_per_day:
            return False, "ip_daily_limit"
        if vid and self.db.visitor_calls("v:" + vid) >= settings.calls_per_visitor_per_day:
            return False, "visitor_daily_limit"
        return True, None

    def record(self, ip: Optional[str], visitor_id: Optional[str]) -> None:
        ip_key, vid = visitor_key(ip, visitor_id).split(":", 1)
        self.db.add_visitor_call("ip:" + ip_key)
        if vid:
            self.db.add_visitor_call("v:" + vid)

    def calls_left(self, ip: Optional[str], visitor_id: Optional[str]) -> int:
        ip_key, vid = visitor_key(ip, visitor_id).split(":", 1)
        by_ip = settings.calls_per_ip_per_day - self.db.visitor_calls("ip:" + ip_key)
        by_visitor = settings.calls_per_visitor_per_day - (self.db.visitor_calls("v:" + vid) if vid else 0)
        return max(0, min(by_ip, by_visitor))

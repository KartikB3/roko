"""SQLite storage: calls, events (audit log and replays), daily spend and visitor counts."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

IST = timezone(timedelta(hours=5, minutes=30))

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
  id TEXT PRIMARY KEY, channel TEXT, started_at TEXT, ended_at TEXT, language TEXT,
  end_reason TEXT, ack_no TEXT, visitor TEXT, complaint TEXT, cost_usd REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS events (
  call_id TEXT, seq INTEGER, t REAL, type TEXT, data TEXT, PRIMARY KEY (call_id, seq)
);
CREATE TABLE IF NOT EXISTS spend (day TEXT PRIMARY KEY, usd REAL);
CREATE TABLE IF NOT EXISTS visitors (day TEXT, visitor TEXT, calls INTEGER, PRIMARY KEY (day, visitor));
CREATE TABLE IF NOT EXISTS provider_spend (provider TEXT PRIMARY KEY, usd REAL);
"""


def today() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d")


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)
        self.lock = threading.Lock()

    def _x(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self.lock:
            return self.conn.execute(sql, args)

    def call_started(self, call_id: str, channel: str, language: str, visitor: Optional[str]) -> None:
        self._x("INSERT OR REPLACE INTO calls (id, channel, started_at, language, visitor) VALUES (?,?,?,?,?)",
                (call_id, channel, datetime.now(IST).isoformat(timespec="seconds"), language, visitor))

    def call_ended(self, call_id: str, reason: str, complaint: dict, cost: float) -> None:
        self._x("UPDATE calls SET ended_at=?, end_reason=?, ack_no=?, language=?, complaint=?, cost_usd=? WHERE id=?",
                (datetime.now(IST).isoformat(timespec="seconds"), reason, complaint.get("ack_no"), complaint.get("language"),
                 json.dumps(complaint, ensure_ascii=False), cost, call_id))

    def add_event(self, call_id: str, evt: dict) -> None:
        self._x("INSERT OR REPLACE INTO events (call_id, seq, t, type, data) VALUES (?,?,?,?,?)",
                (call_id, evt["seq"], evt["t"], evt["type"], json.dumps(evt, ensure_ascii=False)))

    def events(self, call_id: str) -> list[dict]:
        rows = self._x("SELECT data FROM events WHERE call_id=? ORDER BY seq", (call_id,)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def calls(self, limit: int = 50) -> list[dict]:
        rows = self._x("SELECT id, channel, started_at, ended_at, language, end_reason, ack_no, cost_usd "
                       "FROM calls ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
        keys = ["call_id", "channel", "started_at", "ended_at", "language", "end_reason", "ack_no", "cost_usd"]
        return [dict(zip(keys, r)) for r in rows]

    def call(self, call_id: str) -> Optional[dict[str, Any]]:
        r = self._x("SELECT id, channel, started_at, ended_at, language, end_reason, ack_no, complaint FROM calls WHERE id=?",
                    (call_id,)).fetchone()
        if not r:
            return None
        return {"call_id": r[0], "channel": r[1], "started_at": r[2], "ended_at": r[3], "language": r[4],
                "end_reason": r[5], "ack_no": r[6], "complaint": json.loads(r[7]) if r[7] else None}

    def add_spend(self, usd: float) -> float:
        d = today()
        self._x("INSERT INTO spend (day, usd) VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET usd = usd + excluded.usd", (d, usd))
        return self.spend_today()

    def spend_today(self) -> float:
        r = self._x("SELECT usd FROM spend WHERE day=?", (today(),)).fetchone()
        return float(r[0]) if r else 0.0

    def add_provider_spend(self, provider: str, usd: float) -> None:
        self._x("INSERT INTO provider_spend (provider, usd) VALUES (?, ?) "
                "ON CONFLICT(provider) DO UPDATE SET usd = usd + excluded.usd", (provider, usd))

    def provider_spend(self, provider: str) -> float:
        r = self._x("SELECT usd FROM provider_spend WHERE provider=?", (provider,)).fetchone()
        return float(r[0]) if r else 0.0

    def visitor_calls(self, visitor: str) -> int:
        r = self._x("SELECT calls FROM visitors WHERE day=? AND visitor=?", (today(), visitor)).fetchone()
        return int(r[0]) if r else 0

    def add_visitor_call(self, visitor: str) -> None:
        self._x("INSERT INTO visitors (day, visitor, calls) VALUES (?, ?, 1) "
                "ON CONFLICT(day, visitor) DO UPDATE SET calls = calls + 1", (today(), visitor))

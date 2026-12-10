"""Client for the simulated outside systems (govmock/).

With GOVMOCK_URL set (Docker Compose), calls go over HTTP to the govmock service. Without
it (Cloud Run, tests), the same app runs in-process through an ASGI transport, so the
contract is identical either way. If the HTTP service is down, calls fall back in-process.
"""
from __future__ import annotations

import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx

from .models import Complaint, TxnCandidate

log = logging.getLogger("roko.gov")


def _inprocess() -> httpx.AsyncClient:
    try:
        from govmock.app import app as gov_app
    except ModuleNotFoundError:   # running from api/ in a checkout: govmock/ sits next to it
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from govmock.app import app as gov_app
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=gov_app), base_url="http://govmock.local", timeout=15)


class GovClient:
    def __init__(self, base_url: str = ""):
        self.base_url = base_url
        self.remote = httpx.AsyncClient(base_url=base_url, timeout=15) if base_url else None
        self.local = _inprocess()

    async def _call(self, method: str, path: str, json: Any = None) -> dict:
        if self.remote is not None:
            try:
                r = await self.remote.request(method, path, json=json)
                r.raise_for_status()
                return r.json()
            except httpx.HTTPError as e:
                log.warning("govmock at %s unreachable (%s); using in-process simulation", self.base_url, e)
        r = await self.local.request(method, path, json=json)
        r.raise_for_status()
        return r.json()

    async def bank_lookup(self, bank: str, msisdn: Optional[str], amount_inr: int, around: datetime,
                          hint: Optional[str] = None) -> list[TxnCandidate]:
        data = await self._call("POST", "/bank/lookup", {"bank": bank, "msisdn": msisdn, "amount_inr": amount_inr,
                                                        "around": around.isoformat(), "beneficiary_hint": hint})
        return [TxnCandidate(**c) for c in data.get("candidates", [])]

    async def demo_pay(self, msisdn: str, bank: str, amount_inr: int, to: str) -> dict:
        return await self._call("POST", "/bank/pay", {"msisdn": msisdn, "bank": bank, "amount_inr": amount_inr, "to": to})

    async def file_ticket(self, complaint: Complaint) -> dict:
        return await self._call("POST", "/cfcfrms/tickets", complaint.model_dump(mode="json"))

    async def send_sms(self, msisdn: str, body: str) -> None:
        await self._call("POST", "/sms/send", {"to": msisdn, "body": body})

    async def registry(self, identifier: str) -> dict:
        return await self._call("GET", f"/registry/{identifier}")

    async def report(self, identifiers: list[str], call_id: str) -> None:
        await self._call("POST", "/registry/report", {"identifiers": identifiers, "call_id": call_id})

    async def health(self) -> dict:
        try:
            return await self._call("GET", "/health")
        except Exception as e:
            return {"ok": False, "error": str(e)}

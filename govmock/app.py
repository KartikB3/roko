"""Simulated outside systems for the Roko prototype. Nothing here touches a real bank,
the real NCRP / CFCFRMS ticket system or a real SMS gateway.

The contracts mirror what a real integration would need, so each endpoint can later be
swapped for the real service without changing the call flow:

  POST /cfcfrms/tickets        file a complaint, request a hold  -> ack number
  POST /bank/lookup            find a debit by registered mobile + amount + time
  POST /bank/pay               "Demo Pay": put a payment in the simulated ledger
  GET  /bank/ledger/{msisdn}   the simulated ledger for one mobile (masked payees)
  POST /sms/send, GET /sms/{n} SMS outbox
  GET  /registry/{identifier}  how often a UPI ID / phone was reported recently
  POST /registry/report        add confirmed scammer identifiers
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import random
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import FastAPI
from pydantic import BaseModel

IST = timezone(timedelta(hours=5, minutes=30))
DELAY_S = float(os.environ.get("GOVMOCK_DELAY_S", "2.0"))

app = FastAPI(title="Roko simulated systems", version="1.0",
              description="Simulated ticket system, bank lookup, SMS and scammer registry. Not connected to anything real.")

# Phone numbers whose simulated ledger has no matching debit, to show the UTR fallback.
NO_MATCH_MSISDNS = {"+919800000099", "9800000099"}
DEFAULT_MULE = "refund.help@ybl"
BENEFICIARY_BANK = {"ybl": "YES", "okaxis": "AXIS", "oksbi": "SBI", "okhdfcbank": "HDFC", "okicici": "ICICI",
                    "paytm": "PAYTM", "ibl": "ICICI", "axl": "AXIS"}

# open: any story finds a matching debit (the default; keeps every scripted demo working).
# strict: only debits that are really in the ledger are found, so an invented or wrong
# payment gets "I can't find that payment", and no hold is asked for.
LEDGER_MODE = os.environ.get("BANK_LEDGER", "open")
_paid: dict[str, list[dict]] = {}
ORDINARY = [("bescom.bill@okaxis", 1240), ("freshmart@ybl", 386), ("jio.recharge@okicici", 299),
            ("ravi.landlord@oksbi", 12000), ("medplus@paytm", 540), ("swiggy@icici", 412), ("irctc@okhdfcbank", 1780)]

_tickets: dict[str, dict] = {}
_sms: dict[str, list[dict]] = {}
_reports: dict[str, list[datetime]] = {}
# Seeded reports, kept relative to "now" so the demo looks the same at any hour.
_SEEDED_AGO = {"refund.help@ybl": [12, 37], "kyc.update@okaxis": [190], "9123456780": [25, 51]}


def now() -> datetime:
    return datetime.now(IST)


def _digits(seed: str, n: int) -> str:
    h = hashlib.sha256(seed.encode()).hexdigest()
    return "".join(str(int(c, 16) % 10) for c in h)[:n]


class LookupReq(BaseModel):
    bank: str
    msisdn: Optional[str] = None
    amount_inr: int
    around: datetime
    beneficiary_hint: Optional[str] = None


@app.get("/")
def root() -> dict:
    return {"service": "roko-govmock", "simulated": True,
            "note": "Simulated systems for a prototype. Not connected to any bank or government service."}


@app.get("/health")
def health() -> dict:
    return {"ok": True, "simulated": True}


def _key(msisdn: Optional[str]) -> str:
    return "".join(ch for ch in (msisdn or "") if ch.isdigit())[-10:]


def _ordinary(msisdn: Optional[str], bank: str) -> list[dict]:
    """Everyday debits over the last 36 hours, the same for a mobile all day."""
    day = now().strftime("%Y%m%d")
    out = []
    for i, (to, amt) in enumerate(ORDINARY):
        seed = f"{_key(msisdn)}|{bank}|{day}|{i}"
        if int(_digits(seed, 1)) % 3 == 0:
            continue
        at = now() - timedelta(minutes=40 + int(_digits(seed + "t", 4)) % (36 * 60))
        out.append({"ref": "6" + _digits(seed + "ref", 11), "amount_inr": amt, "at": at.isoformat(timespec="minutes"),
                    "channel": "upi", "beneficiary": to, "beneficiary_bank": BENEFICIARY_BANK.get(to.partition("@")[2])})
    return out


def ledger(msisdn: Optional[str], bank: str) -> list[dict]:
    paid = [d for d in _paid.get(_key(msisdn), []) if d.get("bank", bank) == bank]
    return sorted(paid + _ordinary(msisdn, bank), key=lambda d: d["at"], reverse=True)


def _close(d: dict, amount: int, around: datetime) -> bool:
    near_amount = abs(d["amount_inr"] - amount) <= max(100, amount * 0.03)
    near_time = abs((datetime.fromisoformat(d["at"]) - around).total_seconds()) <= 90 * 60
    return near_amount and near_time


class PayReq(BaseModel):
    msisdn: str
    bank: str
    amount_inr: int
    to: str = DEFAULT_MULE


@app.post("/bank/pay")
def bank_pay(p: PayReq) -> dict:
    """Demo Pay: a judge 'sends' money to a scam ID; the debit lands in the simulated ledger."""
    to = p.to.strip().lower()[:60] or DEFAULT_MULE
    seed = f"{_key(p.msisdn)}|{p.bank}|{p.amount_inr}|{random.random()}"
    d = {"ref": "6" + _digits(seed, 11), "amount_inr": max(1, min(p.amount_inr, 10_000_000)),
         "at": now().isoformat(timespec="minutes"), "channel": "upi", "beneficiary": to,
         "beneficiary_bank": BENEFICIARY_BANK.get(to.partition("@")[2]), "bank": p.bank, "demo_pay": True}
    _paid.setdefault(_key(p.msisdn), []).append(d)
    return {"simulated": True, "debit": d}


@app.get("/bank/ledger/{msisdn}")
def bank_ledger(msisdn: str, bank: str = "SBI") -> dict:
    return {"simulated": True, "mode": LEDGER_MODE, "debits": ledger(msisdn, bank)}


@app.post("/bank/lookup")
def bank_lookup(q: LookupReq) -> dict:
    """The victim's bank finds the debit from the registered mobile, amount and a time window.

    Simulation: for any caller, the simulated ledger holds a debit of the stated amount a few
    minutes before the stated time, to the UPI ID the caller mentioned (or a known mule
    account). Seeded "no match" numbers return nothing, which exercises the UTR fallback.
    """
    if q.msisdn in NO_MATCH_MSISDNS:
        return {"simulated": True, "candidates": []}
    around = q.around if q.around.tzinfo else q.around.replace(tzinfo=IST)
    found = [d for d in ledger(q.msisdn, q.bank) if _close(d, q.amount_inr, around)]
    if found or LEDGER_MODE == "strict":
        found.sort(key=lambda d: (abs(d["amount_inr"] - q.amount_inr), abs((datetime.fromisoformat(d["at"]) - around).total_seconds())))
        return {"simulated": True, "candidates": [{k: v for k, v in d.items() if k not in ("bank", "demo_pay")} for d in found[:3]]}
    seed = f"{q.msisdn}|{q.bank}|{q.amount_inr}|{around:%Y%m%d%H}"
    at = around - timedelta(minutes=int(_digits(seed, 1)) % 5)
    if at > now():
        at = now() - timedelta(minutes=1)
    beneficiary = (q.beneficiary_hint or DEFAULT_MULE).lower()
    handle = beneficiary.partition("@")[2]
    cand = {"ref": "6" + _digits(seed + "ref", 11), "amount_inr": q.amount_inr,
            "at": at.isoformat(timespec="minutes"), "channel": "upi", "beneficiary": beneficiary,
            "beneficiary_bank": BENEFICIARY_BANK.get(handle)}
    return {"simulated": True, "candidates": [cand]}


@app.post("/cfcfrms/tickets")
async def file_ticket(complaint: dict[str, Any]) -> dict:
    """Register the complaint and request a lien (hold) on the money at the receiving bank."""
    await asyncio.sleep(DELAY_S)
    ack = "31" + _digits(f"{complaint.get('call_id')}|{random.random()}", 10)
    banks = [b for b in {(complaint.get("bank") or {}).get("value")} if b]
    for t in complaint.get("matched_txns") or []:
        if t.get("beneficiary_bank"):
            banks.append(t["beneficiary_bank"])
    # A hold only on a payment the bank itself confirmed; a caller's word alone gets the
    # complaint registered for an officer to verify, so nobody can freeze an account by phoning in.
    confirmed = bool(complaint.get("matched_txns"))
    rec = {"ack_no": ack, "status": "lien_requested" if confirmed else "registered", "banks": banks if confirmed else [],
           "evidence": "bank_confirmed" if confirmed else "caller_said", "received_at": now().isoformat(timespec="seconds"),
           "call_id": complaint.get("call_id"), "simulated": True}
    _tickets[ack] = {**rec, "complaint": complaint}
    return rec


@app.get("/cfcfrms/tickets/{ack}")
def get_ticket(ack: str) -> dict:
    t = _tickets.get(ack)
    return t or {"error": "not_found", "simulated": True}


class SmsReq(BaseModel):
    to: str
    body: str


@app.post("/sms/send")
def sms_send(m: SmsReq) -> dict:
    msg = {"to": m.to, "body": m.body, "at": now().isoformat(timespec="seconds"), "simulated": True}
    _sms.setdefault(m.to, []).append(msg)
    return {"queued": True, "simulated": True}


@app.get("/sms/{msisdn}")
def sms_list(msisdn: str) -> dict:
    return {"messages": _sms.get(msisdn, []), "simulated": True}


@app.get("/registry/{identifier}")
def registry(identifier: str) -> dict:
    ident = identifier.lower()
    t = now()
    seen = [t - timedelta(minutes=m) for m in _SEEDED_AGO.get(ident, [])] + _reports.get(ident, [])
    last_hour = [s for s in seen if t - s <= timedelta(hours=1)]
    return {"identifier": ident, "reports_last_hour": len(last_hour), "total_reports": len(seen),
            "first_seen": min(seen).isoformat(timespec="minutes") if seen else None, "simulated": True}


class ReportReq(BaseModel):
    identifiers: list[str]
    call_id: str


@app.post("/registry/report")
def registry_report(r: ReportReq) -> dict:
    for ident in r.identifiers:
        _reports.setdefault(ident.lower(), []).append(now())
    return {"recorded": len(r.identifiers), "simulated": True}

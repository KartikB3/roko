"""Money already gone: what the bank's own alert says, where the person stands under RBI's
liability rules, and the letters that follow. Pure code, no model; every rule cites its source.

- read_debit(text): a bank debit alert (SMS) -> amount, when, reference (UTR), payee, bank, account end.
- liability(debit_at, now): RBI's customer-protection clock (circular DBR.No.Leg.BC.78/09.07.005/2017-18,
  6 Jul 2017): reported within 3 working days of the bank's alert -> zero liability for a third-party
  breach; 4-7 working days -> the lower of the amount and a cap by account type; later -> the bank's policy.
  If the person shared an OTP/PIN or approved the payment, they bear the loss until they report it.
- dispute_letter / ombudsman_draft: what to send the bank now, and RBI's Ombudsman after 30 days.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Optional

RBI_LIABILITY = "https://rbi.org.in/Scripts/NotificationUser.aspx?Id=11040"
RBI_CMS = "https://cms.rbi.org.in"
NCRP = "https://cybercrime.gov.in"
CHAKSHU = "https://sancharsaathi.gov.in/sfc/"

# Table 1 of the circular: the most a customer can lose when reporting on working day 4-7.
CAPS = [("Basic savings (BSBD) account", 5000),
        ("Savings account, or a credit card with a limit up to ₹5 lakh", 10000),
        ("Other current accounts, or a credit card above ₹5 lakh", 25000)]

DEBIT_WORDS = r"debited|debit of|spent|withdrawn|sent to|paid to|transferred to|deducted|dr\b|txn of|transaction of|डेबिट|कट गए|ಡೆಬಿಟ್|డెబిట్"
CREDIT_ONLY = r"credited|received|जमा|ಜಮೆ|జమ"


def _amount(s: str) -> Optional[int]:
    m = re.search(r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d{1,2})?)", s, re.I)
    if not m:
        return None
    try:
        return int(float(m.group(1).replace(",", "")))
    except ValueError:
        return None


def _when(s: str, now: datetime) -> Optional[datetime]:
    d = None
    m = re.search(r"\b(\d{1,2})[-/.](\d{1,2}|[A-Za-z]{3})[-/.](\d{2,4})\b", s)
    if m:
        dd, mm, yy = m.groups()
        try:
            month = int(mm) if mm.isdigit() else datetime.strptime(mm[:3].title(), "%b").month
            year = int(yy) + (2000 if len(yy) == 2 else 0)
            d = date(year, month, int(dd))
        except ValueError:
            d = None
    t = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)(?::[0-5]\d)?\s*(am|pm|AM|PM)?", s)
    hh = mm_ = 0
    if t:
        hh, mm_ = int(t.group(1)), int(t.group(2))
        ap = (t.group(3) or "").lower()
        if ap == "pm" and hh < 12:
            hh += 12
        if ap == "am" and hh == 12:
            hh = 0
    if not d and not t:
        return None
    d = d or now.date()
    return datetime(d.year, d.month, d.day, hh, mm_, tzinfo=now.tzinfo)


def read_debit(text: str, now: Optional[datetime] = None) -> Optional[dict]:
    """The facts in a bank's debit alert, or None if this isn't one."""
    from .check.rules import BRANDS, norm
    now = now or datetime.now()
    s = text or ""
    low = norm(s)
    if not re.search(DEBIT_WORDS, low, re.I) or (re.search(CREDIT_ONLY, low) and not re.search(DEBIT_WORDS, low)):
        return None
    amt = _amount(s)
    if not amt:
        return None
    out: dict = {"amount_inr": amt}
    when = _when(s, now)
    if when:
        out["when"] = when.isoformat()
    ref = re.search(r"(?:utr|ref(?:erence)?(?: no\.?)?|rrn|txn id)[\s:#.-]*([A-Za-z0-9]{8,22})", s, re.I)
    if ref:
        out["ref"] = ref.group(1)
    vpa = re.search(r"\b[\w.\-]{2,64}@[a-zA-Z]{2,32}\b", s)
    if vpa:
        out["payee_upi"] = vpa.group(0)
    acct = re.search(r"(?:a/?c|acct|account|card)[^\d]{0,12}(?:x{1,}|\*{1,})(\d{3,4})", s, re.I)
    if acct:
        out["account_end"] = acct.group(1)
    for bid, b in BRANDS.items():
        if b["kind"] == "bank" and any(t in low for t in b["tokens"]):
            out["bank_id"], out["bank"] = b.get("dir") or bid, b["name"]
            break
    out["channel"] = ("UPI" if re.search(r"\bupi\b|vpa|@", low) else "card" if re.search(r"\bcard\b", low)
                      else "ATM" if "atm" in low else "IMPS" if "imps" in low else "NEFT" if "neft" in low else "")
    return out


def working_days_between(start: date, end: date) -> int:
    """Working days after `start` up to and including `end`: Sundays and 2nd/4th Saturdays off
    (public holidays aren't counted here, so this can only err toward urgency)."""
    n, d = 0, start
    while d < end:
        d += timedelta(days=1)
        if d.weekday() == 6:
            continue
        if d.weekday() == 5 and (d.day - 1) // 7 + 1 in (2, 4):
            continue
        n += 1
    return n


def add_working_days(start: date, k: int) -> date:
    d, n = start, 0
    while n < k:
        d += timedelta(days=1)
        if d.weekday() == 6 or (d.weekday() == 5 and (d.day - 1) // 7 + 1 in (2, 4)):
            continue
        n += 1
    return d


def liability(debit_at: Optional[datetime], now: datetime) -> dict:
    """Where the person stands today. Day 0 is the day the bank's alert came."""
    start = (debit_at or now).date()
    used = working_days_between(start, now.date())
    zero_by = add_working_days(start, 3)
    limited_by = add_working_days(start, 7)
    if used <= 3:
        band, en = "zero", (f"Report it to your bank by {zero_by:%a %d %b} (3 working days from the alert). If someone else "
                            "took the money and you didn't share an OTP or PIN, RBI's rules say you shouldn't lose any of it.")
    elif used <= 7:
        band, en = "limited", (f"You're on working day {used}. Report it today: until {limited_by:%a %d %b} RBI caps what you can lose "
                               "at the lower of the amount and ₹5,000 to ₹25,000 depending on the account.")
    else:
        band, en = "policy", ("More than 7 working days have passed, so the bank's own policy decides now. "
                              "Report it anyway: everything after you report is the bank's loss, not yours.")
    return {"band": band, "working_days_used": used, "zero_by": zero_by.isoformat(), "limited_by": limited_by.isoformat(),
            "reversal_within_working_days": 10, "summary": en, "caps": CAPS,
            "caveat": "If you shared an OTP or PIN, or approved the payment yourself, you bear the loss until you report it; after that, the bank does.",
            "source": RBI_LIABILITY}


def dispute_letter(d: dict, bank: str, name: str, now: datetime) -> str:
    """To the bank, today: report, block, reverse, acknowledge."""
    amt = f"Rs {d.get('amount_inr', 0):,}"
    when = d.get("debit_when_text") or "today"
    lines = [
        f"To: {bank}, customer care / fraud reporting",
        f"Date: {now:%d %b %Y}",
        "Subject: Unauthorised electronic transaction: request to block, investigate and reverse",
        "",
        f"I am reporting an unauthorised debit of {amt} from my account"
        + (f" ending {d['account_end']}" if d.get("account_end") else "") + f", on {when}"
        + (f", reference {d['ref']}" if d.get("ref") else "")
        + (f", to {d['payee_upi']}" if d.get("payee_upi") else "") + ". I did not make or approve this payment.",
        "",
        "Please: (1) block further debits on the card/UPI involved; (2) raise a dispute and send me its reference number; "
        "(3) as per RBI's circular on limiting customer liability (6 Jul 2017), credit the amount (shadow reversal) "
        "within 10 working days of this report, value-dated to the transaction date.",
        "",
        f"I am also reporting it on 1930 / cybercrime.gov.in.",
        "",
        f"{name or 'Account holder'}",
    ]
    return "\n".join(lines)


def ombudsman_draft(d: dict, bank: str, name: str, reported_on: date) -> str:
    """To RBI's Ombudsman (cms.rbi.org.in), if the bank hasn't resolved it in 30 days."""
    after = reported_on + timedelta(days=30)
    return "\n".join([
        "RBI Integrated Ombudsman Scheme: complaint (file at cms.rbi.org.in)",
        f"File on or after {after:%d %b %Y} if {bank} has not resolved the complaint, or if its reply is unsatisfactory.",
        "",
        f"Bank: {bank}",
        f"Complaint: unauthorised electronic debit of Rs {d.get('amount_inr', 0):,}"
        + (f", reference {d['ref']}" if d.get("ref") else "") + f", reported to the bank on {reported_on:%d %b %Y}.",
        "The bank has not reversed the amount as required by RBI's circular on limiting customer liability "
        "(DBR.No.Leg.BC.78/09.07.005/2017-18), which puts the burden of proving customer liability on the bank.",
        "Relief sought: credit of the amount, value-dated to the transaction date.",
        "Attach: the bank's debit SMS, your complaint to the bank and its reference number, the 1930/NCRP acknowledgement.",
        "",
        f"{name or 'Account holder'}",
    ])

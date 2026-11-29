"""Format checks for every number Roko writes into a complaint."""
from __future__ import annotations

import re
from typing import Optional

UPI_RE = re.compile(r"\b([a-z0-9][a-z0-9.\-_]{1,255}@[a-z][a-z0-9]{1,63})\b")


def clean_phone(s: str) -> str:
    d = re.sub(r"\D", "", s or "")
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    elif len(d) == 11 and d.startswith("0"):
        d = d[1:]
    return d


def validate_utr(value: str) -> tuple[bool, Optional[str]]:
    d = re.sub(r"\D", "", value or "")
    if len(d) != 12:
        return False, f"len:{len(d)}"
    return True, None


def validate_phone(value: str) -> tuple[bool, Optional[str]]:
    d = clean_phone(value)
    if len(d) != 10:
        return False, f"len:{len(d)}"
    if d[0] not in "6789":
        return False, "prefix"
    return True, None


def validate_upi(value: str) -> tuple[bool, Optional[str]]:
    v = (value or "").strip().lower()
    return (True, None) if UPI_RE.fullmatch(v) else (False, "format")


def validate_amount(value) -> tuple[bool, Optional[str]]:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return False, "nan"
    return (True, None) if 1 <= n <= 10**9 else (False, "range")


def spoken_upi(text: str) -> str:
    """Turn "refund dot help at the rate ybl" into "refund.help@ybl"."""
    s = (text or "").lower()
    s = re.sub(r"\s*(at the rate of|at the rate|at sign|@|एट द रेट|एट|ॲट)\s*", "@", s)
    s = re.sub(r"\s*(dot|डॉट)\s*", ".", s)
    return s


def find_upi(text: str) -> Optional[str]:
    m = UPI_RE.search(spoken_upi(text).replace(" @", "@").replace("@ ", "@"))
    return m.group(1) if m else None


def group_digits(s: str, size: int = 3) -> str:
    d = re.sub(r"\D", "", s or "")
    return " ".join(d[i:i + size] for i in range(0, len(d), size))


def fmt_inr(n: int) -> str:
    """Indian digit grouping: 240000 -> 2,40,000."""
    s = str(int(n))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])

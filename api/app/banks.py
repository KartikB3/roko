"""Bank names as callers say them, mapped to one canonical code."""
from __future__ import annotations

import difflib
from typing import Optional

from .numbers import norm

BANKS: dict[str, tuple[str, list[str]]] = {
    "SBI": ("SBI", ["sbi", "s b i", "state bank", "estate bank", "स्टेट बैंक", "एसबीआई", "एस बी आई", "स्टेट बँक", "एसबीआय"]),
    "HDFC": ("HDFC Bank", ["hdfc", "h d f c", "एचडीएफसी", "एच डी एफ सी"]),
    "ICICI": ("ICICI Bank", ["icici", "i c i c i", "आईसीआईसीआई", "आई सी आई सी आई", "आयसीआयसीआय"]),
    "AXIS": ("Axis Bank", ["axis", "एक्सिस", "अॅक्सिस", "ॲक्सिस"]),
    "KOTAK": ("Kotak Bank", ["kotak", "कोटक"]),
    "PNB": ("Punjab National Bank", ["pnb", "punjab national", "पंजाब नेशनल", "पीएनबी"]),
    "BOB": ("Bank of Baroda", ["bank of baroda", "baroda", "बैंक ऑफ बडौदा", "बडौदा", "बडोदा", "बँक ऑफ बडोदा"]),
    "CANARA": ("Canara Bank", ["canara", "केनरा", "कॅनरा"]),
    "UNION": ("Union Bank", ["union bank", "यूनियन बैंक", "युनियन बँक"]),
    "BOI": ("Bank of India", ["bank of india", "बैंक ऑफ इंडिया", "बँक ऑफ इंडिया"]),
    "IDFC": ("IDFC First Bank", ["idfc", "आईडीएफसी"]),
    "INDUSIND": ("IndusInd Bank", ["indusind", "इंडसइंड"]),
    "YES": ("Yes Bank", ["yes bank", "येस बैंक", "येस बँक"]),
    "PAYTM": ("Paytm Payments Bank", ["paytm payments bank", "पेटीएम पेमेंट्स बैंक"]),
    "AIRTEL": ("Airtel Payments Bank", ["airtel payments bank", "एयरटेल पेमेंट्स बैंक"]),
}


def display_name(code: Optional[str]) -> str:
    return BANKS[code][0] if code in BANKS else (code or "")


def match_bank(text: str) -> Optional[str]:
    """Canonical bank code named in the text, if any."""
    s = norm(text)
    best: tuple[int, Optional[str]] = (0, None)
    for code, (_, aliases) in BANKS.items():
        for alias in aliases:
            a = norm(alias)
            if a in s and len(a) > best[0]:
                best = (len(a), code)
    if best[1]:
        return best[1]
    # Fuzzy match for single Latin words a recogniser may garble ("hdfcc", "icicl").
    latin_aliases = {norm(a): code for code, (_, al) in BANKS.items() for a in al if a.isascii() and " " not in a and len(a) >= 4}
    for token in s.split():
        if not token.isascii() or len(token) < 4:
            continue
        hit = difflib.get_close_matches(token, list(latin_aliases), n=1, cutoff=0.85)
        if hit:
            return latin_aliases[hit[0]]
    return None

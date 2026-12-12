"""The checked directory: official numbers Roko may call for a person.

Roko never dials a number it found in a message, a search result or a model's answer. It
dials only an entry here whose status is "checked" and whose roko_dials is true, or a
number the person gave for someone they know (an employer, a family member). Emergency
lines (112, 1930) are listed so Roko can tell the person about them, never to dial.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

PATH = Path(__file__).parent / "data" / "directory.json"

# Words that point at a kind of organisation when no name is said ("bijli ka message").
KIND_WORDS = {
    "electricity": ["bijli", "बिजली", "light bill", "electricity", "power cut", "बिल", "वीज", "lights", "light cut",
                    "बत्ती", "connection kat", "कनेक्शन कट", "disconnect", "ಕರೆಂಟ್", "ವಿದ್ಯುತ್", "ಬಿಲ್", "ಲೈಟ್",
                    "కరెంట్", "కరెంటు", "విద్యుత్", "బిల్లు"],
    "bank": ["kyc", "केवाईसी", "bank account band", "account block", "खाता बंद", "account freeze", "debit card band",
             "ಕೆವೈಸಿ", "ಖಾತೆ ಬ್ಲಾಕ್", "కేవైసీ", "ఖాతా బ్లాక్"],
    "telecom": ["sim", "सिम", "number band", "नंबर बंद", "ಸಿಮ್", "సిమ్"],
    "post": ["parcel", "पार्सल", "courier", "कूरियर", "ಪಾರ್ಸೆಲ್", "ಕೊರಿಯರ್", "పార్సిల్", "కొరియర్"],
}


@lru_cache(maxsize=1)
def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def entries() -> list[dict]:
    return load()["entries"]


def get(entry_id: str) -> Optional[dict]:
    return next((e for e in entries() if e["id"] == entry_id), None)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def find(text: str, kinds: Optional[set[str]] = None) -> Optional[dict]:
    """The entry a person's words name, longest alias first ("tata power delhi" before "tata power")."""
    s = norm(text)
    best: tuple[int, Optional[dict]] = (0, None)
    for e in entries():
        if kinds and e["kind"] not in kinds:
            continue
        for a in e["aliases"]:
            a = norm(a)
            if len(a) <= 3:
                hit = re.search(rf"(?<![\w]){re.escape(a)}(?![\w])", s)
            else:
                hit = a in s
            if hit and len(a) > best[0]:
                best = (len(a), e)
    return best[1]


def kind_of(text: str) -> Optional[str]:
    s = norm(text)
    for kind, words in KIND_WORDS.items():
        if any(w in s for w in words):
            return kind
    return None


def dialable(entry: dict) -> bool:
    return bool(entry.get("roko_dials")) and entry.get("status") == "checked" and bool(entry.get("numbers"))


def first_number(entry: dict) -> Optional[dict]:
    """The number Roko would actually ring: our line is international (a US Twilio number), which
    can't reach Indian toll-free numbers or short codes, so a published landline or mobile comes first."""
    nums = entry.get("numbers") or []
    from .config import settings
    if not settings.twilio_number.startswith("+91"):
        for n in nums:
            if n.get("type") in ("landline", "mobile") and str(n.get("dial", "")).startswith("+"):
                return n
    return nums[0] if nums else None


def public(entry: dict) -> dict:
    """What a page may show: everything, since it is all public information with sources."""
    return {k: v for k, v in entry.items()}

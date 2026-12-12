"""Names in Indian scripts, written in Latin letters for an English line.

A Kannada or Telugu speaker's calls go out in English, so "ಲಕ್ಷ್ಮಿ" must be said as "Lakshmi",
not handed to an English voice in Kannada script. Devanagari, Kannada and Telugu share one
layout (each letter sits at the same offset in its block), so one table serves all three.
A simple, readable spelling, not a scholarly transliteration.
"""
from __future__ import annotations

import re

BLOCKS = {0x0900: "deva", 0x0C00: "telu", 0x0C80: "knda"}
RUN = re.compile(r"[ऀ-ॿఀ-౿ಀ-೿]+")

VOWELS = {0x05: "a", 0x06: "aa", 0x07: "i", 0x08: "ee", 0x09: "u", 0x0A: "oo", 0x0B: "ru", 0x0E: "e", 0x0F: "e",
          0x10: "ai", 0x12: "o", 0x13: "o", 0x14: "au"}
SIGNS = {0x3E: "aa", 0x3F: "i", 0x40: "ee", 0x41: "u", 0x42: "oo", 0x43: "ru", 0x46: "e", 0x47: "e", 0x48: "ai",
         0x4A: "o", 0x4B: "o", 0x4C: "au"}
CONS = {0x15: "k", 0x16: "kh", 0x17: "g", 0x18: "gh", 0x19: "ng", 0x1A: "ch", 0x1B: "chh", 0x1C: "j", 0x1D: "jh",
        0x1E: "ny", 0x1F: "t", 0x20: "th", 0x21: "d", 0x22: "dh", 0x23: "n", 0x24: "t", 0x25: "th", 0x26: "d",
        0x27: "dh", 0x28: "n", 0x2A: "p", 0x2B: "ph", 0x2C: "b", 0x2D: "bh", 0x2E: "m", 0x2F: "y", 0x30: "r",
        0x31: "r", 0x32: "l", 0x33: "l", 0x34: "zh", 0x35: "v", 0x36: "sh", 0x37: "sh", 0x38: "s", 0x39: "h"}
VIRAMA, ANUSVARA, VISARGA, NUKTA = 0x4D, 0x02, 0x03, 0x3C


def _offset(ch: str) -> int:
    cp = ord(ch)
    for base in BLOCKS:
        if base <= cp < base + 0x80:
            return cp - base
    return -1


def _word(w: str) -> str:
    out: list[str] = []
    south = any(0x0C00 <= ord(c) < 0x0D00 for c in w)   # Kannada and Telugu say the final "a"; Hindi drops it
    pending = False                      # a consonant waiting for its vowel
    for ch in w:
        o = _offset(ch)
        if o in CONS:
            if pending:
                out.append("a")
            out.append(CONS[o])
            pending = True
        elif o in SIGNS:
            out.append(SIGNS[o])
            pending = False
        elif o == VIRAMA:
            pending = False
        elif o in VOWELS:
            if pending:
                out.append("a")
            out.append(VOWELS[o])
            pending = False
        elif o == ANUSVARA:
            if pending:
                out.append("a")
            out.append("n")
            pending = False
        elif o == VISARGA:
            out.append("h")
        elif o == NUKTA or o < 0:
            continue
        elif 0x66 <= o <= 0x6F:          # digits
            if pending:
                out.append("a")
                pending = False
            out.append(str(o - 0x66))
    if pending and (south or len(out) <= 2 or out[-1] in ("y", "v")):
        out.append("a")
    s = "".join(out).replace("aa", "a")     # "Kamala", not "Kamalaa"
    return s[:1].upper() + s[1:]


def to_latin(text: str) -> str:
    """Every run of Devanagari, Kannada or Telugu letters in the text, in Latin letters."""
    return RUN.sub(lambda m: _word(m.group(0)), text) if text else text

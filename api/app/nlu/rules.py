"""Rule-based understanding: the no-key mode and the last fallback.

Deliberately simple and predictable. It reads amounts, times, banks, UTRs, phone numbers
and UPI IDs, and recognises yes, no, corrections, OTP read-outs and requests for a human,
in Hindi, Marathi and English (including Hinglish typed in Latin script), with the
basic words for Kannada and Telugu (yes, no, don't know).
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from ..banks import match_bank
from ..models import NLUResult
from ..numbers import DIGIT_WORDS, digit_runs, digit_string, norm, parse_amount, parse_time
from ..validators import clean_phone, find_upi

MR_MARKERS = ["आहे", "आहेत", "माझ्या", "माझे", "माझा", "मला", "झाले", "झालं", "झाला", "गेले", "गेला", "नाही", "होय",
              "तुम्ही", "काय", "केला", "केले", "बँक", "खात्यातून", "वाजता", "आत्ता", "सांगा", "माहीत", "बरोबर", "मिनिटां"]
HI_MARKERS = ["है", "हैं", "मेरे", "मेरा", "मुझे", "गए", "गया", "नहीं", "हां", "आप", "क्या", "किया", "कटे", "कट", "बैंक",
              "खाते", "बजे", "अभी", "था", "थी", "पता", "सही", "मिनट"]
HINGLISH = ["mere", "mera", "kat", "gaye", "gaya", "hai", "nahi", "nahin", "haan", "paise", "paisa", "kiya", "bhai",
            "abhi", "baje", "pehle", "wala", "kya", "mujhe", "maine", "bataya", "diya", "sahi", "galat", "hua", "ji",
            "aaya", "liya", "khate", "khata", "kar", "dijiye", "meri", "ko", "se", "ka", "ki", "ke", "bulao", "karo",
            "behen", "wale", "raha", "rahi", "tha", "thi", "aap", "hum", "usko", "unko", "kab", "kaise", "rupaye",
            "naam", "mein", "bola", "diye", "denge", "dena", "chahiye", "malik", "seth", "pagar", "bijli"]

YES = {"हां", "हा", "हाँ", "जी", "सही", "बिल्कुल", "बिलकुल", "हो", "होय", "बरोबर", "haan", "han", "ha", "ji", "sahi",
       "bilkul", "yes", "yeah", "yep", "correct", "right", "ok", "okay", "theek", "ठीक", "हम्म", "हाँजी", "जरूर", "zaroor"}
YES |= {"ಹೌದು", "ಹೂಂ", "ಹಾ", "ಸರಿ", "ಮಾಡಿ", "houdu", "haudu", "హా", "అవును", "సరే", "చేయండి", "avunu", "sare"}
from ..help.lines_more import NO_MORE, YES_MORE  # noqa: E402
YES |= YES_MORE
NO = {"ಬೇಡ", "ಇಲ್ಲ", "ಬೇಡಾ", "ಮಾಡಬೇಡಿ", "చేయకండి", "వద్దండి", "beda", "illa", "వద్దు", "లేదు", "కాదు", "vaddu", "ledu", "kaadu", "नहीं", "नही", "ना", "गलत", "नाही", "चूक", "nahi", "nahin", "nai", "na", "galat", "no", "nope", "wrong", "incorrect"}
NO |= NO_MORE
UNKNOWN = ["ಗೊತ್ತಿಲ್ಲ", "gottilla", "ಗೊತ್ತಾಗ್ತಿಲ್ಲ", "తెలియదు", "teliyadu", "తెలీదు", "पता नहीं", "नहीं पता", "मालूम नहीं", "नहीं मालूम", "माहीत नाही", "माहिती नाही", "pata nahi", "nahi pata",
           "nahin pata", "pata nahin", "malum nahi", "don't know", "dont know", "do not know", "not sure", "no idea",
           "नहीं है मेरे पास", "nahi hai mere paas", "i don't have", "i dont have"]
# Asking for a person is a request ("officer se baat karni hai", "talk to a human"), not the word
# "officer" or "agent" alone: scam stories are full of fake CBI officers and customer-care agents.
_PERSON = r"(officer|ऑफिसर|अफसर|अधिकारी|insaan|इंसान|human|aadmi|आदमी|person|police|पुलिस|kisi|किसी|banda|बंदे)"
HUMAN_REQUEST = [
    re.compile(_PERSON + r"\s+(se|से|ko|को)?\s*(baat|बात)\s*(karni|karna|karao|karwao|karwa|kara|करनी|करना|कराओ|करवाओ|करवा|करा|"
               r"chahiye|चाहिए)"),
    re.compile(r"\b(talk|speak)\s+(to|with)\s+(a|an|the|some|any)?\s*(real\s+)?(person|human|officer|someone|agent|operator)"),
    re.compile(r"\b(real person|human please|connect me|transfer me|transfer the call)\b"),
    re.compile(r"(माणसाशी|अधिकाऱ्याशी|अधिकाऱ्यांशी)\s*(बोलायचं|बोलायचे|बोलू|बोलणं)"),
]
# "the officer said I must talk to the police": reported speech is part of the story, not a request.
REPORTED = ["ne kaha", "ne bola", "ने कहा", "ने बोला", "bol raha", "bol rahe", "बोल रहा", "बोल रहे", "keh raha",
            "keh rahe", "कह रहा", "कह रहे", "said", "told me", "asked me", "bola ki", "बोला कि", "kaha ki", "कहा कि",
            "म्हणाला", "म्हणाले", "video call", "वीडियो कॉल"]


def asks_for_human(s: str) -> bool:
    if any(r in s for r in REPORTED):
        return False
    return any(p.search(s) for p in HUMAN_REQUEST)
THREAT = ["धमकी", "dhamki", "threat", "blackmail", "ब्लैकमेल", "kidnap", "अपहरण", "nude", "न्यूड", "मार देंगे",
          "maar denge", "जान से", "extortion", "sextortion", "video viral", "वीडियो वायरल"]
SENSITIVE_WORDS = {"otp": "otp", "ओटीपी": "otp", "pin": "pin", "पिन": "pin", "mpin": "pin", "एमपिन": "pin",
                   "cvv": "cvv", "सीवीवी": "cvv"}
DISTRESS = ["please help", "मदद", "प्लीज", "बचा", "रो रहा", "रो रही", "घबरा", "घाबर", "sab chala gaya", "सब चला गया",
            "panic", "scared", "darr", "डर", "help me", "bachao", "बचाओ"]
FRAUD_TYPES = {
    "digital_arrest": ["digital arrest", "डिजिटल अरेस्ट", "cbi", "सीबीआई", "customs", "कस्टम", "ed officer", "arrest",
                       "गिरफ्तार", "पार्सल", "parcel"],
    "investment": ["investment", "trading", "stock", "शेयर", "इन्वेस्टमेंट", "task", "टास्क", "crypto"],
    "card": ["credit card", "debit card", "card", "कार्ड", "क्रेडिट", "डेबिट"],
    "netbanking": ["net banking", "netbanking", "नेट बैंकिंग"],
    "upi": ["upi", "यूपीआई", "phonepe", "फोनपे", "gpay", "google pay", "गूगल पे", "paytm", "पेटीएम", "bhim", "qr",
            "क्यूआर", "collect request", "scan"],
}
FILLER = {"hai", "है", "is", "mera", "मेरा", "माझा", "number", "नंबर", "aaya", "आया", "aya", "tha", "था", "code", "कोड",
          "was", "to", "toh", "तो", "ka", "का", "की", "ye", "yeh", "यह", "ये", "आहे", "my", "the", "number", "it's", "its"}


def detect_language(text: str) -> str:
    s = norm(text)
    ta, bn = len(re.findall(r"[஀-௿]", s)), len(re.findall(r"[ঀ-৿]", s))
    if ta or bn:
        return "ta" if ta >= bn else "bn"
    kn, te = len(re.findall(r"[ಀ-೿]", s)), len(re.findall(r"[ఀ-౿]", s))
    if kn or te:
        return "kn" if kn >= te else "te"
    if re.search(r"[ऀ-ॿ]", s):  # Devanagari
        mr = sum(1 for w in MR_MARKERS if w in s)
        hi = sum(1 for w in HI_MARKERS if w in s)
        return "mr" if mr > hi else "hi"
    words = set(re.findall(r"[a-z]+", s))
    return "hi" if len(words & set(HINGLISH)) >= 1 else "en"


def _tokens(s: str) -> list[str]:
    return re.findall(r"\d+|[\wऀ-ॿఀ-౿ಀ-೿']+", s)


def _is_digit_tok(t: str) -> bool:
    return t.isdigit() or t in DIGIT_WORDS


def _digit_val(t: str) -> str:
    return t if t.isdigit() else str(DIGIT_WORDS.get(t, ""))


def sensitive(text: str) -> Optional[str]:
    """OTP, PIN or CVV being read out: a keyword followed (or preceded) closely by 4–8 digits."""
    toks = _tokens(norm(text))
    for i, tok in enumerate(toks):
        kind = SENSITIVE_WORDS.get(tok)
        if not kind:
            continue
        # digits after the keyword, allowing two filler words ("OTP hai 4 8 2 ...")
        j, fillers = i + 1, 0
        while j < len(toks) and not _is_digit_tok(toks[j]) and fillers < 2:
            if toks[j] in SENSITIVE_WORDS:
                break
            fillers += 1
            j += 1
        digits = ""
        while j < len(toks) and _is_digit_tok(toks[j]):
            digits += _digit_val(toks[j])
            j += 1
        if 4 <= len(digits) <= 8:
            return kind
        # digits right before the keyword ("482917 OTP hai")
        k, before = i - 1, ""
        while k >= 0 and _is_digit_tok(toks[k]):
            before = _digit_val(toks[k]) + before
            k -= 1
        if 4 <= len(before) <= 8:
            return kind
    return None


def redact(text: str) -> str:
    """Remove every digit and spoken digit, so a read-out OTP never reaches a log or a model."""
    out = re.sub(r"[0-9०-९]", "•", text)
    words = sorted({w for w in DIGIT_WORDS if len(w) > 2}, key=len, reverse=True)
    if words:
        out = re.sub(r"(?<![\wऀ-ॿఀ-౿ಀ-೿])(" + "|".join(map(re.escape, words)) + r")(?![\wऀ-ॿఀ-౿ಀ-೿])", "•", out,
                     flags=re.IGNORECASE)
    return out


def _yes_no(s: str) -> Optional[str]:
    words = _tokens(s)
    if not words:
        return None
    if any(p in s for p in UNKNOWN):
        return None
    head = words[:3]
    if any(w in NO for w in head):
        return "no"
    if any(w in YES for w in head):
        return "yes"
    if len(words) <= 5:
        if any(w in NO for w in words):
            return "no"
        if any(w in YES for w in words):
            return "yes"
    return None


_LAST = {"आखिरी", "आखरी", "aakhri", "akhri", "aakhiri", "last", "शेवटचा", "शेवटचं", "शेवटचा", "अंतिम"}
_FIRST = {"पहला", "pehla", "pahla", "first", "पहिला"}


def _correction(s: str) -> Optional[dict]:
    toks = _tokens(s)
    for i, tok in enumerate(toks):
        if tok in _LAST or tok in _FIRST:
            for t in toks[i + 1:i + 5]:
                if _is_digit_tok(t):
                    return {"position": "last" if tok in _LAST else "first", "value": _digit_val(t)}
    return None


def parse(text: str, *, expecting: Optional[str], now: datetime) -> NLUResult:
    s = norm(text)
    res = NLUResult(language=detect_language(text), source="rules")
    words = _tokens(s)
    if not words:
        res.intent = "unclear"
        return res

    kind = sensitive(text)
    if kind:
        res.sensitive = kind
        return res
    if any(w in s for w in THREAT):
        res.threat = True
    if asks_for_human(s):
        res.intent = "ask_human"
        return res
    if any(w in s for w in DISTRESS):
        res.distress = 0.8

    unknown = any(p in s for p in UNKNOWN)
    if unknown and expecting in ("transaction_ids", "scammer", "scammer_phone"):
        res.intent = "answer"
        res.fields = {"unknown": "scammer" if expecting == "scammer_phone" else expecting}
        return res

    yn = _yes_no(s)
    corr = _correction(s)
    fields: dict = {}
    upi = find_upi(text)
    digits = digit_string(text)

    if expecting in ("transaction_ids", "scammer_phone") or (expecting == "scammer" and not upi):
        if len(digits) >= 4:
            key = "scammer_phone" if expecting in ("scammer", "scammer_phone") else expecting
            fields[key] = digits
    else:
        for run in digit_runs(text):
            if len(run) == 12 and "transaction_ids" not in fields:
                fields["transaction_ids"] = run
            elif len(clean_phone(run)) == 10 and clean_phone(run)[0] in "6789" and "scammer_phone" not in fields:
                fields["scammer_phone"] = clean_phone(run)

    if expecting not in ("transaction_ids", "scammer_phone", "scammer"):
        amount = parse_amount(text)
        if amount:
            fields["amount_inr"] = amount
    when = parse_time(text, now)
    if when:
        fields["fraud_time"] = when.isoformat(timespec="minutes")
    bank = match_bank(text)
    if bank:
        fields["bank"] = bank
    if upi:
        fields["scammer_upi_id"] = upi
    for ftype, kws in FRAUD_TYPES.items():
        if any(w in s for w in kws):
            fields["fraud_type"] = ftype
            break

    res.fields = fields
    if expecting == "ongoing_contact" and yn:
        res.ongoing_contact = yn == "yes"
    substantive = fields.keys() - {"fraud_type"}
    if yn == "no" and corr:
        res.intent = "correction"
        res.correction = corr
    elif yn and not substantive:
        res.intent = yn
    elif yn == "no" and substantive:
        res.intent = "correction"
    elif substantive:
        res.intent = "answer" if expecting else "report"
    elif len(words) <= 1 and not yn:
        res.intent = "unclear"
    else:
        res.intent = "off_topic" if expecting else "report"
    return res

"""Understanding what an office says back: one structured answer, decided by code.

The rule reader below runs on every reply. A model (Claude Haiku, then Gemini) may read the
reply too when keys are set, but its answer goes through the same checks: an amount or a
reference number counts only if those digits were actually said, and a date only if it
falls in the next 120 days. The person is told what the code concluded, never what a
model wrote.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from .. import budget
from ..config import settings
from ..http import client
from ..numbers import digit_string, norm, parse_amount

log = logging.getLogger("roko.hear")

# What the office's reply is, for the question Roko asked.
#   answer: "no"  the thing in question does not exist (no dues, no such message)
#           "yes" it does (a bill is unpaid, KYC is pending)
#           "promised" a date was given (wages), "refused" they won't
#           "need_person" they will only talk to the account holder
#           "unclear" nothing usable yet
#   act:    what the reply asks of Roko: "hold", "who", "pay", "secret", or None


@dataclass
class Heard:
    answer: str = "unclear"
    act: Optional[str] = None
    amount_inr: Optional[int] = None
    reference: Optional[str] = None
    promised_date: Optional[str] = None
    language: str = "hi"
    gloss_en: Optional[str] = None
    source: str = "rules"

    def to_dict(self) -> dict:
        return asdict(self)


POSITIVE_DUES = ["बकाया है", "बाकी है", "बाक़ी है", "baaki hai", "pending hai", "due hai", "baki hai", "bakaya hai", "outstanding", "is pending",
                 "is due", "are due", "unpaid", "not paid", "nahi bhara", "नहीं भरा", "भरा नहीं", "bhara nahi",
                 "पेंडिंग है", "ड्यू है", "there is a bill", "there is an unpaid", "yes there is", "haan pending",
                 "हाँ बकाया", "notice hai", "नोटिस है", "kyc pending", "केवाईसी पेंडिंग", "थकबाकी आहे", "बाकी आहे"]
NEGATIVE = ["no dues", "no pending", "nothing pending", "nothing is pending", "no bill", "no notice", "all clear", "clear hai",
            "क्लियर है", "कोई बकाया नहीं", "बकाया नहीं", "बाकी नहीं", "koi bakaya nahi", "bakaya nahi", "baki nahi",
            "koi bill nahi", "कोई बिल नहीं", "कोई नोटिस नहीं", "koi notice nahi", "pending nahi", "पेंडिंग नहीं",
            "we don't", "we do not", "we never", "never send", "don't send", "do not send", "nahi bhejte", "नहीं भेजते",
            "kabhi nahi", "कभी नहीं", "fake", "फ़ेक", "फेक", "fraud", "फ्रॉड", "धोखा", "scam", "स्कैम", "no such",
            "aisa kuch nahi", "ऐसा कुछ नहीं", "nothing like that", "not from us", "हमारा नहीं", "humara nahi",
            "थकबाकी नाही", "काही बाकी नाही", "आम्ही पाठवत नाही", "not pending", "not due", "no outstanding",
            "nothing outstanding", "nothing due", "no kyc", "baaki nahi", "baaki nahin", "बाक़ी नहीं", "baki nahin",
            "nahi bheja", "nahin bheja", "नहीं भेजा", "didn't send", "did not send", "not sent by", "humne nahi", "hamne nahi",
            "हमने नहीं", "aisa koi sms nahi", "aisa koi message nahi", "ऐसा कोई मैसेज नहीं", "kuch baaki nahi", "कुछ बाकी नहीं"]
NEED_PERSON = ["account holder", "खाताधारक", "khatadharak", "registered mobile", "रजिस्टर्ड", "verify", "verification",
               "वेरिफ", "date of birth", "जन्म तिथि", "khud call", "ख़ुद कॉल", "खुद कॉल", "customer ko", "ग्राहक को ख़ुद",
               "can't share", "cannot share", "can not share", "privacy", "nahi bata sakte", "नहीं बता सकते",
               "third party", "तीसरे", "consumer himself", "consumer herself", "only the customer", "sirf customer"]
HOLD = ["hold", "होल्ड", "ek minute", "एक मिनट", "ek second", "एक सेकंड", "rukiye", "रुकिए", "ruko", "wait", "line par",
        "लाइन पर", "checking", "check kar", "चेक कर", "देख रहा", "देख रही", "dekh raha", "dekh rahi", "let me check"]
WHO = ["who is this", "who are you", "kaun bol", "कौन बोल", "aap kaun", "आप कौन", "robot", "machine", "are you ai",
       "are you a bot", "insaan ho", "इंसान हो", "कोण बोलतंय"]
ASK_SECRET = ["otp", "ओटीपी", "pin", "पिन", "cvv", "password", "पासवर्ड", "aadhaar number", "आधार नंबर", "pan number"]
ASK_PAY = ["aap pay", "आप पे", "pay kar dijiye", "पेमेंट कर दीजिए", "भुगतान कर दीजिए", "you pay", "you can pay", "pay now",
           "fine bharna", "penalty", "जुर्माना", "jama kar", "जमा कर"]
REFUSE = ["nahi denge", "नहीं देंगे", "won't pay", "will not pay", "not paying", "kuch nahi milega", "कुछ नहीं मिलेगा",
          "nahi milega", "नहीं मिलेगा", "paise nahi hai", "पैसे नहीं है", "no money", "kaam chhod", "काम छोड़",
          "don't call", "mat karo call", "देणार नाही"]
YES = ["haan", "han", "हाँ", "हां", "ji haan", "जी हाँ", "yes", "yeah", "sure", "ok", "okay", "bilkul", "बिल्कुल",
       "zaroor", "ज़रूर", "जरूर", "theek hai", "ठीक है", "हो", "होय"]
NO = ["nahi", "nahin", "नहीं", "नही", "no", "nope", "na", "ना", "नाही"]
PAID = ["de diya", "de diye", "दे दिया", "दे दिए", "already paid", "has been paid", "paid already", "pay kar diya",
        "payment kar diya", "पेमेंट कर दिया", "bhej diya", "bhej diye", "भेज दिया", "भेज दिए", "दिले आहेत", "पाठवले"]
FAMILY_YES = ["call karta", "call karti", "call karunga", "call karungi", "कॉल करता", "कॉल करती", "कॉल करूँगा",
              "कॉल करूंगा", "कॉल करूँगी", "aa raha", "आ रहा", "aa rahi", "आ रही", "on my way", "i'll call", "i will call",
              "calling her", "calling him", "abhi karta", "abhi karti", "अभी करता", "अभी करती", "jaata hoon", "जाता हूँ",
              "jaati hoon", "जाती हूँ", "पोहोचतो", "करतो फोन"]
FAMILY_NO = ["can't", "cannot", "busy", "बिज़ी", "बिजी", "bahar hoon", "बाहर हूँ", "nahi kar sakta", "नहीं कर सकता",
             "nahi kar sakti", "नहीं कर सकती", "nahi aa sakta", "नहीं आ सकता"]

# "Did you send a message asking for money?" No means it was a scam.
CHECK_NO = ["didn't send", "did not send", "didnt send", "not me", "wasn't me", "was not me", "i'm fine", "i am fine", "im fine",
            "i'm okay", "i am okay", "i'm ok", "all good", "nahi bheja", "nahin bheja", "नहीं भेजा", "नही भेजा", "maine nahi", "मैंने नहीं",
            "मैने नहीं", "theek hoon", "thik hoon", "ठीक हूँ", "ठीक हूं", "scam", "fraud", "फ्रॉड", "फ़्रॉड", "mera nahi", "मेरा नहीं",
            "कोई मैसेज नहीं", "koi message nahi", "no message", "never sent", "पाठवला नाही", "मी ठीक आहे", "बरा आहे"]
CHECK_YES = ["i sent", "yes i did", "i did send", "maine bheja", "मैंने भेजा", "मैने भेजा", "haan bheja", "हाँ भेजा", "मी पाठवला"]

REF_WORDS = r"(ref|reference|complaint|ticket|docket|token|request|srn|sr no|रेफ़रेंस|रेफरेंस|रेफ्रेंस|शिकायत|कंप्लेंट|टिकट|नंबर|number|क्रमांक)"

_WEEKDAYS = {
    0: ["monday", "somvar", "सोमवार", "सोमवारी"], 1: ["tuesday", "mangalvar", "मंगलवार"], 2: ["wednesday", "budhvar", "बुधवार"],
    3: ["thursday", "guruvar", "गुरुवार", "brihaspativar"], 4: ["friday", "shukravar", "शुक्रवार"],
    5: ["saturday", "shanivar", "शनिवार"], 6: ["sunday", "ravivar", "रविवार", "itvaar", "इतवार"],
}


def _has(s: str, words: list[str]) -> bool:
    for w in words:
        if w.isascii() and len(w) <= 4 and " " not in w:
            if re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", s):
                return True
        elif w in s:
            return True
    return False


NEGATORS = {"no", "not", "nothing", "never", "without", "isn't", "aren't", "koi", "कोई", "zero"}


def _has_unnegated(s: str, words: list[str]) -> bool:
    """Like _has, but "no KYC pending" or "nothing outstanding" doesn't count as the phrase."""
    for w in words:
        for m in re.finditer(re.escape(w), s):
            before = _words(s[:m.start()])[-3:]
            if not any(b in NEGATORS for b in before):
                return True
    return False


def _words(s: str) -> list[str]:
    return re.findall(r"[\wऀ-ॿఀ-౿ಀ-೿']+", s)


def _head_yes_no(s: str) -> Optional[str]:
    w = _words(s)[:3]
    if any(x in NO for x in w):
        return "no"
    if any(x in YES for x in w):
        return "yes"
    return None


def reference_in(text: str) -> Optional[str]:
    s = norm(text)
    m = re.search(REF_WORDS + r"[^\d]{0,24}((?:\d[\s\-]?){5,20})", s)
    if m:
        d = re.sub(r"\D", "", m.group(2))
        return d if 5 <= len(d) <= 20 else None
    if re.search(REF_WORDS, s):
        d = digit_string(text)
        return d if 5 <= len(d) <= 20 else None
    return None


def date_in(text: str, now: datetime) -> Optional[datetime]:
    s = norm(text)
    if _has(s, ["parso", "परसों", "day after tomorrow", "परवा"]):
        return now + timedelta(days=2)
    if _has(s, ["kal", "कल", "tomorrow", "उद्या"]):
        return now + timedelta(days=1)
    if _has(s, ["aaj", "आज", "today", "आज संध्याकाळी"]):
        return now
    if _has(s, ["agle hafte", "अगले हफ़्ते", "अगले हफ्ते", "next week", "पुढच्या आठवड्यात"]):
        return now + timedelta(days=7)
    if _has(s, ["mahine ke end", "month end", "end of the month", "महीने के आख़िर", "महीने के अंत", "mahine ke aakhir"]):
        nxt = (now.replace(day=28) + timedelta(days=4))
        return nxt - timedelta(days=nxt.day)
    m = re.search(r"(\d+)\s*(din|दिन|days?|दिवसात)", s)
    if m and 0 < int(m.group(1)) <= 60:
        return now + timedelta(days=int(m.group(1)))
    m = re.search(r"(\d{1,2})\s*(tarikh|tareekh|तारीख|तारीख़|तारखेला|th|st|nd|rd)\b", s)
    if m and 1 <= int(m.group(1)) <= 31:
        day = int(m.group(1))
        try:
            d = now.replace(day=day)
        except ValueError:
            d = None
        if d is None or d.date() < now.date():
            nxt = now.replace(day=1) + timedelta(days=32)
            try:
                d = nxt.replace(day=day)
            except ValueError:
                return None
        return d
    for wd, names in _WEEKDAYS.items():
        if _has(s, names):
            ahead = (wd - now.weekday()) % 7 or 7
            return now + timedelta(days=ahead)
    return None


def hear_rules(text: str, purpose: str, now: datetime) -> Heard:
    """purpose: "verify" (is something real / is a bill due), "wages" or "family"."""
    s = norm(text)
    h = Heard()
    h.reference = reference_in(text)
    amt = parse_amount(text)
    if amt and not (h.reference and str(amt) in h.reference):
        h.amount_inr = amt
    if re.search(r"[ऀ-ॿ]", s):  # Devanagari
        h.language = "mr" if _has(s, ["आहे", "नाही", "आम्ही"]) else "hi"
    elif re.search(r"\b(hai|nahi|ji|haan|kya|aap)\b", s):
        h.language = "hi"
    else:
        h.language = "en"

    if _has(s, WHO):
        h.act = "who"
    elif _has(s, ASK_SECRET):
        h.act = "secret"
    elif _has(s, ASK_PAY) and purpose != "verify":
        h.act = "pay"

    if purpose == "family_check":
        if _has(s, CHECK_NO):
            h.answer = "no"
        elif _has(s, CHECK_YES) or _head_yes_no(s) == "yes":
            h.answer = "yes"
        elif _head_yes_no(s) == "no":
            h.answer = "no"
        if h.answer == "unclear" and _has(s, HOLD):
            h.act = h.act or "hold"
        return h

    if purpose == "family":
        if _has(s, FAMILY_NO):
            h.answer = "no"
        elif _has(s, FAMILY_YES) or _head_yes_no(s) == "yes":
            h.answer = "yes"
        elif _head_yes_no(s) == "no":
            h.answer = "no"
        if h.answer == "unclear" and _has(s, HOLD):
            h.act = h.act or "hold"
        return h

    if purpose == "wages":
        if _has(s, PAID):
            h.answer = "paid"
        elif _has(s, REFUSE):
            h.answer = "refused"
        else:
            d = date_in(text, now)
            if d and now.date() <= d.date() <= (now + timedelta(days=120)).date():
                h.answer = "promised"
                h.promised_date = d.date().isoformat()
            elif _head_yes_no(s) == "no":
                h.answer = "refused"
        if h.answer == "unclear" and _has(s, HOLD):
            h.act = h.act or "hold"
        return h

    # verify
    if _has(s, NEED_PERSON):
        h.answer = "need_person"
    elif _has_unnegated(s, POSITIVE_DUES):
        h.answer = "yes"
    elif _has(s, NEGATIVE):
        h.answer = "no"
    else:
        yn = _head_yes_no(s)
        if yn:
            h.answer = yn
    if h.answer == "unclear" and h.act is None and _has(s, HOLD):
        h.act = "hold"
    if h.act == "secret" and h.answer == "unclear":
        h.answer = "need_person"
    return h


# ---------- the model reader (optional; same checks) ----------

SYSTEM = """You read one reply from a person at an office (a utility, a bank, an employer, or a family member) that Roko, an AI assistant, has phoned on someone's behalf. You never talk. Call record_reply once.
- purpose "verify": Roko asked whether a bill, notice or pending KYC exists, or whether the office sends a kind of message. answer "no" if it does not exist or the office says the message is not theirs; "yes" if it exists; "need_person" if they will only speak to the account holder; "unclear" otherwise.
- purpose "wages": answer "promised" with promised_date (YYYY-MM-DD) if they say when they will pay; "paid" if they say it is already paid; "refused" if they won't; "unclear" otherwise.
- purpose "family": answer "yes" if they will call or go to the person now; "no" if they can't.
- purpose "family_check": Roko asked whether they sent a message asking for money. answer "no" if they didn't send it, or say they're fine and it wasn't them; "yes" if they did send it; "unclear" otherwise.
- act: "hold" if they ask Roko to wait, "who" if they ask who is calling, "pay" if they ask Roko to pay, "secret" if they ask for an OTP, PIN, password or ID number; else "none".
- amount_inr and reference: only digits actually said. Never invent.
- gloss_en: a short faithful English translation."""

SCHEMA = {"type": "object", "properties": {
    "answer": {"type": "string", "enum": ["no", "yes", "need_person", "promised", "refused", "paid", "unclear"]},
    "act": {"type": "string", "enum": ["hold", "who", "pay", "secret", "none"]},
    "amount_inr": {"type": "integer"}, "reference": {"type": "string"}, "promised_date": {"type": "string"},
    "language": {"type": "string", "enum": ["hi", "mr", "en"]}, "gloss_en": {"type": "string"}},
    "required": ["answer", "act", "language", "gloss_en"]}

ALLOWED = {"verify": {"no", "yes", "need_person", "unclear"}, "wages": {"promised", "refused", "paid", "unclear"},
           "family": {"yes", "no", "unclear"}, "family_check": {"yes", "no", "unclear"}, "fraud": {"need_person", "unclear"}}


def check_model(data: dict, text: str, purpose: str, now: datetime, base: Heard, source: str) -> Heard:
    spoken = re.sub(r"\D", "", norm(text)) + " " + digit_string(text)
    h = Heard(source=source, language=data.get("language") if data.get("language") in ("hi", "mr", "en", "kn", "te", "ta", "bn") else base.language)
    ans = data.get("answer")
    h.answer = ans if ans in ALLOWED[purpose] else "unclear"
    act = data.get("act")
    h.act = act if act in ("hold", "who", "pay", "secret") else None
    if data.get("amount_inr") and str(int(data["amount_inr"])) in spoken.replace(" ", "") + str(base.amount_inr or ""):
        h.amount_inr = int(data["amount_inr"])
    ref = re.sub(r"\D", "", str(data.get("reference") or ""))
    if ref and ref in spoken:
        h.reference = ref
    if h.answer == "promised":
        try:
            d = datetime.fromisoformat(str(data.get("promised_date"))).date()
            if now.date() <= d <= (now + timedelta(days=120)).date():
                h.promised_date = d.isoformat()
            else:
                h.answer = "unclear"
        except ValueError:
            h.answer = "unclear"
    h.gloss_en = (data.get("gloss_en") or "")[:300] or None
    # Code's own reading wins where it is sure: a refusal or a need for the account holder.
    if base.answer in ("need_person", "refused") and h.answer != base.answer:
        h.answer = base.answer
    h.reference = h.reference or base.reference
    h.amount_inr = h.amount_inr or base.amount_inr
    return h


async def _haiku(text: str, purpose: str, question_en: str, now: datetime) -> dict:
    body = {"model": settings.nlu_model, "max_tokens": 400, "thinking": {"type": "disabled"},
            "system": SYSTEM,
            "tools": [{"name": "record_reply", "description": "Record the office's reply.", "input_schema": SCHEMA}],
            "tool_choice": {"type": "tool", "name": "record_reply"},
            "messages": [{"role": "user", "content": json.dumps({"purpose": purpose, "roko_asked": question_en,
                                                                  "today": now.date().isoformat(), "reply": text},
                                                                 ensure_ascii=False)}]}
    r = await client().post("https://api.anthropic.com/v1/messages", json=body, timeout=settings.nlu_timeout_s,
                            headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01"})
    r.raise_for_status()
    data = r.json()
    usage = data.get("usage", {})
    budget.add("anthropic", usage.get("input_tokens", 0) * 0.10 / 1e6 + usage.get("output_tokens", 0) * 0.50 / 1e6)
    for block in data.get("content", []):
        if block.get("type") == "tool_use":
            return block.get("input", {})
    raise ValueError("no tool_use")


async def _gemini(text: str, purpose: str, question_en: str, now: datetime) -> dict:
    from ..nlu.gemini import generate_json
    payload = json.dumps({"purpose": purpose, "roko_asked": question_en, "today": now.date().isoformat(), "reply": text},
                         ensure_ascii=False)
    data = await generate_json(settings.nlu_fallback_model, [{"text": payload}], SCHEMA, settings.nlu_timeout_s, system=SYSTEM)
    u = data.pop("_usage", {})
    budget.add("gemini", u.get("promptTokenCount", 0) * 0.10 / 1e6 + u.get("candidatesTokenCount", 0) * 0.40 / 1e6)
    return data


async def hear(text: str, purpose: str, question_en: str, now: datetime) -> Heard:
    """Rules first; then Haiku, or Gemini when there's no Anthropic key, checked by code."""
    base = hear_rules(text, purpose, now)
    if not text.strip():
        return base
    if settings.anthropic_api_key and budget.ok("anthropic"):
        model, name = _haiku, "haiku"
    elif settings.gemini_api_key and budget.ok("gemini"):
        model, name = _gemini, "gemini"
    else:
        return base
    try:
        data = await asyncio.wait_for(model(text, purpose, question_en, now), timeout=settings.nlu_timeout_s)
        return check_model(data, text, purpose, now, base, name)
    except Exception as e:   # slow or down: the rules answer stands
        log.warning("office reply %s failed: %s", name, repr(e)[:200])
    return base

"""Understanding the person in the help line: which of four situations, and the details.

  is_this_real  a message or call they are unsure about ("bijli katne ka message aaya")
  money_gone    money already left their account (handed to the report flow)
  owe_me        someone owes them money: wages, a deposit, a refund
  threatened    threats, fake police, extortion

Rules always run. A model (Claude Haiku) may also read the story when a key is set; its
answer is checked the same way as everywhere else: a phone number or account digits count
only if those digits were said, and a situation must be one of the four.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .. import budget, directory
from ..config import settings
from ..http import client
from ..nlu import rules
from ..numbers import digit_runs, digit_string, norm, parse_amount
from ..validators import clean_phone
from .lines import MONTH_WORDS, RELATIONS

log = logging.getLogger("roko.help.nlu")

SITUATIONS = ("is_this_real", "money_gone", "owe_me", "threatened")

MONEY_GONE = ["kat gaye", "kat gaya", "कट गए", "कट गये", "कट गया", "chale gaye", "चले गए", "nikal gaye", "निकल गए",
              "debit ho", "डेबिट हो", "gaye account se", "lost money", "money was taken", "money taken", "was debited",
              "got debited", "गेले", "उडाले", "paise gaye", "पैसे गए", "bhej diye", "भेज दिए", "transfer kar diye",
              "ट्रांसफर कर दिए", "de diye", "दे दिए", "loot", "लूट",
              # everyday English ("15,000 went from my account", "someone took 15000", "I lost 20,000 to a scam")
              "went from my", "gone from my", "taken from my", "took", "stole", "stolen", "lost", "deducted",
              "withdrawn", "withdrew", "cheated", "scammed", "unauthorised", "unauthorized", "i didn't make",
              "i did not make", "i sent", "i paid", "i transferred",
    "ಹಣ ಹೋಯಿತು", "ಹಣ ಹೋಗಿದೆ", "ದುಡ್ಡು ಹೋಯ್ತು", "ಕಟ್ ಆಗಿದೆ", "ಡೆಬಿಟ್ ಆಗಿದೆ", "ಕಳುಹಿಸಿಬಿಟ್ಟೆ", "డబ్బు పోయింది", "డబ్బులు పోయాయి", "కట్ అయింది", "డెబిట్ అయింది", "పంపేశాను"]
REAL_Q = ["message aaya", "मैसेज आया", "sms aaya", "एसएमएस आया", "call aaya", "कॉल आया", "is this real", "is it real",
          "asli hai", "असली है", "sach hai", "सच है", "fake hai", "फ़ेक है", "फेक है", "real hai", "khara aahe", "खरा आहे",
          "मेसेज आला", "कॉल आला", "link aaya", "लिंक आया", "bol raha hai", "keh raha", "कह रहा", "बोल रहा", "katne wala",
          "कटने वाला", "katega", "कटेगा", "band ho jayega", "बंद हो जाएगा", "band hoga", "बंद होगा", "notice", "नोटिस",
          "suspicious", "shak", "शक", "pata nahi asli", "message saying", "got a message", "got a call", "says my",
    "ಮೆಸೇಜ್ ಬಂತು", "ಮೆಸೇಜ್ ಬಂದಿದೆ", "ಕಾಲ್ ಬಂತು", "ಕಾಲ್ ಬಂದಿದೆ", "ನಿಜವೇ", "ನಿಜಾನಾ", "ನಕಲಿ", "ಕಟ್ ಆಗುತ್ತೆ", "ಕಟ್ ಆಗುತ್ತದೆ", "ಬ್ಲಾಕ್ ಆಗುತ್ತೆ", "ಲಿಂಕ್", "ಅನುಮಾನ", "మెసేజ్ వచ్చింది", "కాల్ వచ్చింది", "నిజమేనా", "నకిలీ", "కట్ అవుతుంది", "బ్లాక్ అవుతుంది", "లింక్", "అనుమానం"]
OWE = ["paise nahi diye", "पैसे नहीं दिए", "salary nahi", "सैलरी नहीं", "tankhwah", "तनख़्वाह", "तनख्वाह", "pagar",
       "पगार", "majduri", "मजदूरी", "mazdoori", "wages", "salary", "not paid", "hasn't paid", "haven't been paid",
       "owes me", "owe me", "deposit wapas", "डिपॉजिट वापस", "advance wapas", "refund nahi", "रिफंड नहीं", "hisab nahi",
       "हिसाब नहीं", "baki hai paise", "पैसे बाकी", "dena hai", "देना है", "rok rakhe", "रोक रखे", "pagar dila nahi",
       "पगार दिला नाही", "payment nahi kiya", "पेमेंट नहीं किया",
    "ಸಂಬಳ", "ಕೂಲಿ", "ಹಣ ಕೊಟ್ಟಿಲ್ಲ", "ದುಡ್ಡು ಕೊಟ್ಟಿಲ್ಲ", "ಕೊಟ್ಟಿಲ್ಲ", "జీతం", "కూలి", "డబ్బు ఇవ్వలేదు", "ఇవ్వలేదు"]
THREAT = ["drugs", "ड्रग्स", "narcotics", "नारकोटिक्स", "money laundering", "मनी लॉन्ड्रिंग", "customs", "कस्टम",
          "police will", "police aayegi", "पुलिस आएगी", "police case", "पुलिस केस", "illegal parcel", "dhamki", "धमकी", "threat", "blackmail", "ब्लैकमेल", "arrest", "अरेस्ट", "गिरफ्तार", "giraftar", "jail", "जेल",
          "video call", "वीडियो कॉल", "digital arrest", "डिजिटल अरेस्ट", "cbi", "सीबीआई", "police wala", "पुलिस वाला",
          "maar denge", "मार देंगे", "viral kar", "वायरल कर", "photo viral", "nude", "न्यूड", "kidnap", "अपहरण",
          "case darj", "केस दर्ज", "fir hoga", "warrant", "वॉरंट", "वारंट", "dhamkaya", "धमकाया", "धमकी दिली", "डर लग",
    "ಬೆದರಿಕೆ", "ಬೆದರಿಸು", "ಅರೆಸ್ಟ್", "ಬಂಧಿಸ", "ಜೈಲು", "ವಿಡಿಯೋ ಕಾಲ್", "ಡ್ರಗ್ಸ್", "ಪೊಲೀಸ್ ಬರು", "ಸಾಯಿಸ್ತ", "ಕೊಲ್ಲುತ್ತ", "బెదిరింపు", "బెదిరిస్త", "అరెస్ట్", "జైలు", "వీడియో కాల్", "డ్రగ్స్", "పోలీసులు వస్తా", "చంపేస్త"]
UNKNOWN = rules.UNKNOWN + ["nahi pata", "नहीं पता", "पता नहीं", "nahi maloom", "maloom nahi", "माहीत नाही", "no idea",
                           "माहित नाही", "माहिती नाही", "ठाऊक नाही", "mahit nahi", "maahit nahi", "mahiti nahi", "thauk nahi",
                           "pata nahin", "nahin pata", "yaad nahi", "याद नहीं", "i don't remember", "don't remember"]
# "Who are you?", "Are you a bot?", "What can you do?": answered, then the question again.
META = ["kaun bol raha", "कौन बोल रहा", "aap kaun", "आप कौन", "tum kaun", "तुम कौन", "kaun ho", "कौन हो", "who are you",
        "who is this", "who's this", "who is speaking", "bot ho", "बॉट हो", "robot", "रोबोट", "ai ho", "एआई हो", "insaan ho",
        "इंसान हो", "machine ho", "मशीन हो", "are you a bot", "are you human", "are you a human", "are you real", "are you ai",
        "are you a robot", "kya kar sakte", "क्या कर सकते", "kya karte ho", "क्या करते हो", "what can you do", "how can you help",
        "what do you do", "kaise madad", "कैसे मदद", "तुम्ही कोण", "कोण बोलतंय", "कोण बोलत", "काय करू शकता", "तुम्ही बॉट",
    "ಯಾರು ಮಾತಾಡ್ತಿರೋದು", "ಯಾರು ಮಾತನಾಡುತ್ತಿರುವುದು", "ಯಾರು ಮಾತಾಡ್ತಿರುವುದು", "ನೀವು ಯಾರು", "ನೀನು ಯಾರು", "ರೋಬೋಟ್", "ಬಾಟ್", "ಮನುಷ್ಯರಾ", "ಏನು ಮಾಡಬಲ್ಲಿರಿ", "ಏನು ಮಾಡ್ತೀರಾ", "ఎవరు మాట్లాడుతున్నారు", "మీరు ఎవరు", "నువ్వు ఎవరు", "రోబో", "బాట్", "మనిషా", "ఏం చేయగలరు", "ఏం చేస్తారు"]
# A prize or job that wants money first: a scam by rule, whoever sent it.
PRIZE = ["lottery", "लॉटरी", "inaam", "इनाम", "prize", "जीता", "jeeta", "jeete", "won ", "you have won", "kbc", "केबीसी",
         "lucky draw", "लकी ड्रॉ", "gift", "गिफ्ट", "job offer", "नौकरी", "naukri", "बक्षीस", "लॉटरी लागली",
    "ಲಾಟರಿ", "ಬಹುಮಾನ", "ಗೆದ್ದಿ", "ಗಿಫ್ಟ್", "ಉದ್ಯೋಗ", "లాటరీ", "బహుమతి", "గెలిచారు", "గెలుచుకున్నారు", "గిఫ్ట్", "ఉద్యోగం"]
PAY_FIRST = ["pehle", "पहले", "fee", "फीस", "charge", "चार्ज", "processing", "registration", "tax", "टैक्स", "bhejo", "भेजो",
             "bhejne", "भेजने", "pay ", "deposit", "जमा", "आधी पैसे", "भरा", "transfer",
    "ಮೊದಲು", "ಫೀಸ್", "ಶುಲ್ಕ", "ಕಟ್ಟಿ", "ಕಳುಹಿಸಿ", "ಟ್ಯಾಕ್ಸ್", "ముందు", "ఫీజు", "కట్టండి", "పంపండి", "ట్యాక్స్", "చార్జ్"]
NAME_STOP = {"mera", "मेरा", "naam", "नाम", "hai", "है", "my", "name", "is", "i'm", "im", "i", "am", "main", "मैं", "mai",
             "maza", "माझं", "माझे", "nav", "नाव", "aahe", "आहे", "ji", "जी", "call", "me", "mujhe", "मुझे", "bolo", "बोलो",
             "boliye", "बोलिए", "ka", "ki", "को", "ko", "the", "it's", "its", "this", "बोलते", "कहिए", "कहते", "hun", "hoon",
             "हूँ", "हूं", "sir", "madam", "haan", "han", "ha", "हाँ", "हां", "हा", "हो", "होय", "ho", "hoy", "yes", "no",
             "nahi", "नहीं", "नाही", "ok", "okay", "ओके", "theek", "ठीक", "achha", "अच्छा", "ruko", "रुको",
             "ನನ್ನ", "ಹೆಸರು", "ನಾನು", "ಅಂತ", "ಎಂದು", "ಹೌದು", "ಬೇಡ", "ಇಲ್ಲ", "ಸರಿ", "ಅವರು", "ಹೇಳಿ",
             "నా", "పేరు", "నేను", "అని", "అవును", "వద్దు", "లేదు", "సరే", "గారు", "చెప్పండి"}
from .lines_more import NAME_STOP_MORE  # noqa: E402
NAME_STOP |= NAME_STOP_MORE


# "No, that's all", "bas", "thank you": the person is done.
DONE_WORDS = ["bas", "बस", "that's all", "thats all", "nothing else", "kuch nahi", "कुछ नहीं", "thank", "thanks", "shukriya",
              "शुक्रिया", "dhanyavad", "धन्यवाद", "bye", "बाय", "theek hai", "ठीक है", "ok", "okay", "ओके", "चालेल", "धन्यवाद",
              "काही नाही", "बस्स",
    "ಧನ್ಯವಾದ", "ಥ್ಯಾಂಕ್ಸ್", "ಅಷ್ಟೇ", "ಏನೂ ಇಲ್ಲ", "ಸಾಕು", "ಸರಿ", "ధన్యవాదాలు", "థాంక్స్", "అంతే", "ఏమీ లేదు", "చాలు", "సరే"]


def is_meta(text: str) -> bool:
    """A question about Roko itself, short enough not to be part of a story."""
    if len(text.split()) > 8:
        return False
    s = norm(text)
    # whole words only: "ai ho" must not fire inside "kai hours"
    return any(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", s) if w.isascii() else w in s for w in META)


def pay_first(text: str) -> bool:
    s = norm(text)
    return _has(s, PRIZE) and _has(s, PAY_FIRST)


@dataclass
class Said:
    situation: Optional[str] = None
    office_id: Optional[str] = None
    kind: Optional[str] = None            # electricity | bank | telecom | post (from words, no name)
    yes_no: Optional[str] = None
    unknown: bool = False
    digits: Optional[str] = None
    phone: Optional[str] = None
    amount_inr: Optional[int] = None
    month: Optional[str] = None
    relation: Optional[str] = None
    name: Optional[str] = None
    sensitive: Optional[str] = None
    ongoing: Optional[bool] = None
    language: str = "hi"
    gloss_en: Optional[str] = None
    source: str = "rules"
    extra: dict = field(default_factory=dict)


def _has(s: str, words: list[str]) -> bool:
    for w in words:
        if w.isascii() and len(w) <= 4 and " " not in w:
            if re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", s):
                return True
        elif w in s:
            return True
    return False


def situation_of(text: str) -> Optional[str]:
    s = norm(text)
    if _has(s, THREAT):
        # A fake officer who already took money is a money-gone case first.
        if _has(s, MONEY_GONE) and parse_amount(text):
            return "money_gone"
        return "threatened"
    if _has(s, OWE):
        return "owe_me"
    if _has(s, MONEY_GONE) and (parse_amount(text) or "account" in s or "खाते" in s or "खात्या" in s
                                       or "ಖಾತೆ" in s or "ಅಕೌಂಟ್" in s or "ఖాతా" in s or "అకౌంట్" in s):
        return "money_gone"
    if _has(s, REAL_Q) or directory.find(text) or directory.kind_of(text):
        return "is_this_real"
    return None


def first_name(text: str) -> Optional[str]:
    words = re.findall(r"[A-Za-zऀ-ॿఀ-౿ಀ-೿]+", text)
    cand = [w for w in words if norm(w) not in NAME_STOP and len(w) >= 2]
    if not cand:
        return None
    w = cand[0]
    return w[:1].upper() + w[1:] if w.isascii() else w


def relation_of(text: str) -> Optional[str]:
    s = norm(text)
    for rel, (_names, words) in RELATIONS.items():
        if _has(s, words):
            return rel
    return None


def month_of(text: str) -> Optional[str]:
    s = norm(text)
    for m, words in MONTH_WORDS.items():
        if _has(s, [norm(w) for w in words]):
            return m
    if _has(s, ["pichle mahine", "पिछले महीने", "last month", "मागच्या महिन्याचा", "मागच्या महिन्यात"]):
        return "last_month"
    return None


def parse(text: str, *, expecting: Optional[str]) -> Said:
    s = norm(text)
    out = Said(language=rules.detect_language(text))
    out.sensitive = rules.sensitive(text)
    if out.sensitive:
        return out
    yn = rules._yes_no(s)
    out.yes_no = yn
    out.unknown = _has(s, UNKNOWN)
    out.situation = situation_of(text)
    entry = directory.find(text)
    if entry:
        out.office_id = entry["id"]
    out.kind = directory.kind_of(text)
    runs = digit_runs(text)
    spoken = digit_string(text)
    for run in runs:
        p = clean_phone(run)
        if len(p) == 10 and p[0] in "6789":
            out.phone = p
            break
    if not out.phone and expecting in ("employer_phone", "family") and len(clean_phone(spoken)) == 10:
        out.phone = clean_phone(spoken)
    if expecting == "fact":
        d = max(runs, key=len) if runs else ""
        if len(d) < 4 and len(spoken) >= 4:
            d = spoken
        out.digits = d or None
    amt = parse_amount(text)
    if amt and not (out.phone and str(amt) in out.phone):
        out.amount_inr = amt
    out.month = month_of(text)
    out.relation = relation_of(text)
    if expecting in ("name", "employer"):
        out.name = first_name(text)
    if expecting == "ongoing" and yn:
        out.ongoing = yn == "yes"
    return out


# ---------- optional model reader ----------

SYSTEM = """You are the understanding step of Roko, an AI assistant on a phone line in India that helps people check whether a message or call is real, chase money owed to them, or get help when threatened. You never talk to the caller. Read one utterance (Hindi, Marathi, Kannada, Telugu, English or a mix) and call record once.
- situation: "is_this_real" (unsure if a message/call is genuine), "money_gone" (money already left their account), "owe_me" (someone owes them wages, a deposit or a refund), "threatened" (threats, fake police, extortion), or "none".
- organisation: the organisation the message claims to be from, as said (e.g. "MSEDCL", "SBI", "TRAI"), or "".
- digits: an account, consumer or tracking number they read out, digits only, exactly as said.
- phone: a 10-digit Indian mobile number they gave, digits only.
- amount_inr, month (english month name), relation (sister, brother, son, daughter, wife, husband, mother, father, friend), name (a first name they gave).
- yes_no: "yes", "no" or "none". unknown: true if they say they don't know.
- gloss_en: a short faithful English translation. Never invent digits."""

SCHEMA = {"type": "object", "properties": {
    "situation": {"type": "string", "enum": list(SITUATIONS) + ["none"]},
    "organisation": {"type": "string"}, "digits": {"type": "string"}, "phone": {"type": "string"},
    "amount_inr": {"type": "integer"}, "month": {"type": "string"}, "relation": {"type": "string"},
    "name": {"type": "string"}, "yes_no": {"type": "string", "enum": ["yes", "no", "none"]},
    "unknown": {"type": "boolean"}, "gloss_en": {"type": "string"}},
    "required": ["situation", "yes_no", "gloss_en"]}


def check_model(data: dict, text: str, base: Said, source: str = "haiku") -> Said:
    """Code keeps the last word: digits must have been said; rules win on safety calls."""
    out = Said(**{k: getattr(base, k) for k in Said.__dataclass_fields__})
    out.source = source
    spoken = re.sub(r"\D", "", norm(text)) + " " + digit_string(text)
    if not base.situation and data.get("situation") in SITUATIONS:
        out.situation = data["situation"]
    if not base.office_id and data.get("organisation"):
        e = directory.find(str(data["organisation"]))
        if e:
            out.office_id = e["id"]
    d = re.sub(r"\D", "", str(data.get("digits") or ""))
    if d and d in spoken and not base.digits:
        out.digits = d
    p = clean_phone(re.sub(r"\D", "", str(data.get("phone") or "")))
    if len(p) == 10 and p in spoken and not base.phone:
        out.phone = p
    if data.get("amount_inr") and not base.amount_inr:
        a = int(data["amount_inr"])
        if str(a) in spoken.replace(" ", "") or (parse_amount(text) or -1) == a:
            out.amount_inr = a
    if not base.relation and str(data.get("relation") or "").lower() in RELATIONS:
        out.relation = str(data["relation"]).lower()
    if not base.month and str(data.get("month") or "").lower() in MONTH_WORDS:
        out.month = str(data["month"]).lower()
    if not base.yes_no and data.get("yes_no") in ("yes", "no"):
        out.yes_no = data["yes_no"]
    if not base.name and data.get("name") and re.fullmatch(r"[A-Za-zऀ-ॿఀ-౿ಀ-೿]{2,20}", str(data["name"])):
        n = str(data["name"])
        if n.lower() in norm(text) or n in text:
            out.name = n
    out.unknown = base.unknown or bool(data.get("unknown"))
    out.gloss_en = (data.get("gloss_en") or "")[:300] or None
    return out


async def _haiku(text: str, expecting: Optional[str]) -> dict:
    body = {"model": settings.nlu_model, "max_tokens": 400, "thinking": {"type": "disabled"}, "system": SYSTEM,
            "tools": [{"name": "record", "description": "Record what the caller said.", "input_schema": SCHEMA}],
            "tool_choice": {"type": "tool", "name": "record"},
            "messages": [{"role": "user", "content": json.dumps({"listening_for": expecting, "utterance": text},
                                                                 ensure_ascii=False)}]}
    r = await client().post("https://api.anthropic.com/v1/messages", json=body, timeout=settings.nlu_timeout_s,
                            headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01"})
    r.raise_for_status()
    data = r.json()
    u = data.get("usage", {})
    budget.add("anthropic", u.get("input_tokens", 0) * 0.10 / 1e6 + u.get("output_tokens", 0) * 0.50 / 1e6)
    for block in data.get("content", []):
        if block.get("type") == "tool_use":
            return block.get("input", {})
    raise ValueError("no tool_use")


async def _gemini(text: str, expecting: Optional[str]) -> dict:
    from ..nlu.gemini import generate_json
    data = await generate_json(settings.nlu_fallback_model,
                               [{"text": json.dumps({"listening_for": expecting, "utterance": text}, ensure_ascii=False)}],
                               SCHEMA, settings.nlu_timeout_s, system=SYSTEM)
    u = data.pop("_usage", {})
    budget.add("gemini", u.get("promptTokenCount", 0) * 0.10 / 1e6 + u.get("candidatesTokenCount", 0) * 0.40 / 1e6)
    return data


async def understand(text: str, *, expecting: Optional[str], now: Optional[datetime] = None) -> Said:
    """Rules first; then Haiku, or Gemini when there's no Anthropic key. Code checks what the
    model says against the words actually spoken; slow or down, the rules' reading stands."""
    base = parse(text, expecting=expecting)
    if base.sensitive or not text.strip():
        return base       # an OTP never leaves this server
    if settings.anthropic_api_key and budget.ok("anthropic"):
        model, name = _haiku, "haiku"
    elif settings.gemini_api_key and budget.ok("gemini"):
        model, name = _gemini, "gemini"
    else:
        return base
    try:
        data = await asyncio.wait_for(model(text, expecting), timeout=settings.nlu_timeout_s)
        return check_model(data, text, base, name)
    except Exception as e:
        log.warning("help nlu %s failed: %s", name, repr(e)[:200])
    return base

"""Spoken-number parsing for Hindi, Marathi and English.

Speech-to-text returns numbers in many shapes: "48000", "48,000", "अड़तालीस हज़ार",
"2 lakh 40 hazaar", "चार एक दो सात ...", "double five". Everything here is plain code,
so a misheard number is caught by validation, never guessed by a model.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Optional

NUKTA = "़"
DEV_DIGITS = str.maketrans("०१२३४५६७८९೦೧೨೩೪೫೬೭೮೯౦౧౨౩౪౫౬౭౮౯", "0123456789" * 3)


def norm(text: str) -> str:
    """Lower-case, ASCII digits (Devanagari, Kannada, Telugu), Devanagari spelling variants folded together."""
    s = (text or "").translate(DEV_DIGITS).replace(NUKTA, "").replace("ँ", "ं").replace("।", " ").replace("॥", " ")
    s = s.replace("\u200c", "").replace("\u200d", "")   # joiners Kannada and Telugu text often carries
    return s.lower()


# Hindi 0-100 in order (two words for zero first).
_HI = """शून्य जीरो
एक दो तीन चार पांच छह सात आठ नौ दस
ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस
इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस
इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अडतीस उनतालीस चालीस
इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अडतालीस उनचास पचास
इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ
इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सडसठ अडसठ उनहत्तर सत्तर
इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी
इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे
इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे सौ"""

WORD_NUMBERS: dict[str, float] = {}
_hi_words = _HI.split()
WORD_NUMBERS[_hi_words[0]] = 0
WORD_NUMBERS[_hi_words[1]] = 0
for i, w in enumerate(_hi_words[2:], start=1):
    WORD_NUMBERS[w] = i
# Marathi 1-100 where it differs from Hindi ("तेरा" is left out: in Hindi it means "your").
_MR = """एक दोन तीन चार पाच सहा सात आठ नऊ दहा
अकरा बारा - चौदा पंधरा सोळा सतरा अठरा एकोणीस वीस
एकवीस बावीस तेवीस चोवीस पंचवीस सव्वीस सत्तावीस अठ्ठावीस एकोणतीस तीस
एकतीस बत्तीस तेहतीस चौतीस पस्तीस छत्तीस सदतीस अडतीस एकोणचाळीस चाळीस
एक्केचाळीस बेचाळीस त्रेचाळीस चव्वेचाळीस पंचेचाळीस सेहेचाळीस सत्तेचाळीस अठ्ठेचाळीस एकोणपन्नास पन्नास
एक्कावन्न बावन्न त्रेपन्न चोपन्न पंचावन्न छप्पन्न सत्तावन्न अठ्ठावन्न एकोणसाठ साठ
एकसष्ट बासष्ट त्रेसष्ट चौसष्ट पासष्ट सहासष्ट सदुसष्ट अडुसष्ट एकोणसत्तर सत्तर
एक्काहत्तर बाहत्तर त्र्याहत्तर चौर्‍याहत्तर पंचाहत्तर शहात्तर सत्याहत्तर अठ्ठ्याहत्तर एकोणऐंशी ऐंशी
एक्याऐंशी ब्याऐंशी त्र्याऐंशी चौऱ्याऐंशी पंच्याऐंशी शहाऐंशी सत्त्याऐंशी अठ्ठ्याऐंशी एकोणनव्वद नव्वद
एक्याण्णव ब्याण्णव त्र्याण्णव चौऱ्याण्णव पंच्याण्णव शहाण्णव सत्त्याण्णव अठ्ठ्याण्णव नव्व्याण्णव शंभर"""
for i, w in enumerate(_MR.split(), start=1):
    if w != "-" and w not in WORD_NUMBERS:
        WORD_NUMBERS[w] = i
WORD_NUMBERS.update({
    # Hindi spelling variants
    "छः": 6, "छे": 6, "पाँच": 5, "पांच": 5,
    # Romanised Hindi
    "shunya": 0, "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "paanch": 5,
    "panch": 5, "chhah": 6, "chhe": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "bees": 20, "tees": 30, "chalees": 40, "chaalis": 40, "chalis": 40, "pachaas": 50,
    "pachas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90, "sau": 100,
    # English
    "zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
})
# Romanised Hindi 11-99, as speech-to-text writes Hinglish ("pandrah hazaar", "adtalis hazaar").
_ROMAN = """gyarah barah terah chaudah pandrah solah satrah atharah unnis bees
ikkis bais teis chaubis pachis chhabbis sattais athais untis tees
ikattis battis taintis chauntis paintis chhattis saintis adtis untalis chalis
iktalis bayalis taintalis chavalis paintalis chhiyalis saintalis adtalis unchas pachas
ikyavan bavan tirpan chauvan pachpan chhappan sattavan athavan unsath saath
iksath basath tirsath chaunsath painsath chhiyasath sadsath adsath unhattar sattar
ikhattar bahattar tihattar chauhattar pachhattar chhihattar satattar athhattar unasi assi
ikyasi bayasi tirasi chaurasi pachasi chhiyasi sattasi athasi navasi nabbe
ikyanve banve tiranve chauranve pachanve chhiyanve sattanve athanve ninyanve""".split()


def _roman_variants(w: str) -> set[str]:
    """Spellings speech-to-text produces for one word: pandrah / pandra, chalis / chaalis / chalees."""
    out = {w, w.rstrip("h")}
    for a, b in (("is", "ees"), ("is", "ess"), ("a", "aa"), ("th", "tth"), ("ch", "chh"), ("d", "r"), ("v", "w"), ("an", "un")):
        for x in list(out):
            if a in x:
                out.add(x.replace(a, b, 1))
    return out


for _i, _w in enumerate(_ROMAN, start=11):
    for _v in _roman_variants(_w):
        # skip spellings that are everyday words: "tera" (your), "saath" (with) is kept as before
        if _v not in WORD_NUMBERS and _v not in {"tera", "bas", "base", "das", "bees"} and len(_v) > 3:
            WORD_NUMBERS[_v] = _i
for _v, _n in {"pachchis": 25, "pacchis": 25, "chabbis": 26, "chhabis": 26, "atthais": 28, "atthaees": 28,
               "ikatis": 31, "iktis": 31, "chattis": 36, "artalis": 48, "artaalees": 48, "adtaalis": 48,
               "athtalis": 48, "chappan": 56, "atthavan": 58, "chausath": 64, "pachattar": 75,
               "ninyanave": 99, "baara": 12, "gyaara": 11, "chauda": 14, "pandra": 15, "sola": 16}.items():
    WORD_NUMBERS.setdefault(_v, _n)
FRACTIONS = {"डेढ": 1.5, "dedh": 1.5, "ढाई": 2.5, "dhai": 2.5, "adhai": 2.5}
DIGIT_WORDS = {w: int(v) for w, v in WORD_NUMBERS.items() if v < 10 and w not in {"oh"}}
DIGIT_WORDS["oh"] = 0
REPEATS = {"double": 2, "डबल": 2, "triple": 3, "ट्रिपल": 3}

MULT = r"(?P<mult>करोड|कोटी|crore|crores|लाख|lakh|lakhs|lac|हजार|hazaar|hazar|hajar|thousand|k|सौ|sau|hundred)"
MULT_VALUE = {
    "करोड": 10**7, "कोटी": 10**7, "crore": 10**7, "crores": 10**7,
    "लाख": 10**5, "lakh": 10**5, "lakhs": 10**5, "lac": 10**5,
    "हजार": 1000, "hazaar": 1000, "hazar": 1000, "hajar": 1000, "thousand": 1000, "k": 1000,
    "सौ": 100, "sau": 100, "hundred": 100,
}

_WORD_RE = re.compile(r"[\wऀ-ॿఀ-౿ಀ-೿']+", re.UNICODE)


def _words_to_digits(s: str) -> str:
    """Replace number words with numerals, keeping everything else."""
    def repl(m: re.Match) -> str:
        w = m.group(0)
        if w in FRACTIONS:
            return str(FRACTIONS[w])
        if w in WORD_NUMBERS and w not in {"oh", "do", "k", "सौ", "sau", "hundred"}:
            v = WORD_NUMBERS[w]
            return str(int(v))
        return w
    return _WORD_RE.sub(repl, s)


_HALF = {"साढे": 0.5, "saadhe": 0.5, "sadhe": 0.5, "saade": 0.5, "साडे": 0.5,
         "सवा": 0.25, "sava": 0.25, "sawa": 0.25, "पौने": -0.25, "paune": -0.25}


def _fractions(s: str) -> str:
    """"साढ़े तीन लाख" -> "3.5 लाख"; "सवा दो" -> "2.25"."""
    def repl(m: re.Match) -> str:
        return str(float(m.group(2)) + _HALF[m.group(1)])
    s = re.sub(r"(" + "|".join(_HALF) + r")\s+(\d+)", repl, s)
    # "सवा लाख" = 1.25 lakh
    return re.sub(r"(" + "|".join(_HALF) + r")\s+(?=(लाख|lakh|करोड|crore|हजार|hazaar|thousand))",
                  lambda m: str(1 + _HALF[m.group(1)]) + " ", s)


def _strip_non_amounts(s: str) -> str:
    s = re.sub(r"\b\d{1,2}[:.]\d{2}\b(?!\s*(लाख|lakh|lac|करोड|कोटी|crore|हजार|hazaar|thousand))", " ", s)
    s = re.sub(r"\d+\s*(बजे|baje|बजकर|वाजता|वाजले|o'?clock|am|pm)\b", " ", s)
    s = re.sub(r"\d+\s*(मिनट|मिनिट\S*|minutes?|mins?|min|घंटे|घंटा|ghante|ghanta|hours?|hrs?|तास\S*|सेकंड|seconds?)", " ", s)
    return s


# Words around an amount that say it was lost ("48,000 kat gaye", "lost 48,000") or that it
# is a balance, not a loss ("3 lakh the", "out of 3 lakh"). Hindi puts the verb after the
# number, English before it.
_LOSS_AFTER = re.compile(r"^[^.।,;]{0,28}?(कट|गए|गये|गई|भेज|निकल|डेबिट|ट्रांसफर|चले|ले लि|ले गए|kat|kaat|gaye|gaya|gayi|chale|"
                         r"bhej|nikal|debit|transfer|le li|le gay|lost|taken|deducted|gone|sent|गेले|कापले|पाठवले)")
_LOSS_BEFORE = re.compile(r"(lost|took|taken|stole|debited|deducted|sent|transferred|paid|गंवा|गवा)[^.।,;]{0,14}$")
_BALANCE_AFTER = re.compile(r"^\s*(rupaye\s+|रुपये\s+|rs\.?\s+)?(the|tha|thi|थे|था|थी|होते|hote|balance|बैलेंस|me the|mein the|में थे)\b")
_BALANCE_BEFORE = re.compile(r"(balance|बैलेंस|out of|of my|account mein|खाते में|में से)[^.।,;]{0,10}$")
_THEN = re.compile(r"^[\s,]*(rupaye|रुपये|rs\.?)?[\s,]*(phir|fir|then|aur|and|और|फिर|uske baad|उसके बाद|dobara|दोबारा|पुन्हा|आणि)\b")


def parse_amount(text: str) -> Optional[int]:
    """Best guess at a rupee amount in an utterance, or None.

    The amount lost wins over a balance mentioned beside it ("3 lakh the, usme se 48,000 kat
    gaye" is 48,000), and payments told one after another are added up ("pehle 25,000 phir
    40,000" is 65,000)."""
    s = _strip_non_amounts(_fractions(_words_to_digits(norm(text))))
    # "do lakh": "do" is also "give", so it only counts as 2 before a multiplier
    s = re.sub(r"\bdo\s+(?=(lakh|lac|hazaar|hazar|hajar|crore|thousand)\b)", "2 ", s)
    pattern = re.compile(
        r"(?P<cur>₹|rs\.?|inr|rupees?|rupaye|रुपये|रुपए|रुपया|रुपयांचे|रुपये)?\s*"
        r"(?P<num>\d[\d,]*(?:\.\d+)?)\s*" + MULT + r"?(?![\wऀ-ॿఀ-౿ಀ-೿])"
        r"\s*(?P<cur2>₹|rs\.?|rupees?|rupaye|रुपये|रुपए|रुपया)?",
        re.UNICODE,
    )
    parts: list[tuple[int, int, float, int, bool]] = []  # start, end, value, mult, has_currency
    for m in pattern.finditer(s):
        raw = m.group("num").replace(",", "")
        try:
            num = float(raw)
        except ValueError:
            continue
        mult = MULT_VALUE.get((m.group("mult") or "").lower(), 1)
        has_cur = bool(m.group("cur") or m.group("cur2"))
        parts.append((m.start(), m.end(), num, mult, has_cur))

    candidates: list[int] = []
    i = 0
    while i < len(parts):
        start, end, num, mult, cur = parts[i]
        if mult == 1 and not cur:
            digits = len(str(int(num)))
            if digits >= 9 or num < 10:   # phone numbers, UTRs, stray digits
                i += 1
                continue
        value = num * mult
        last_mult = mult
        j = i + 1
        # "2 lakh 40 hazaar", "48 हजार 500"
        while j < len(parts) and last_mult > 1:
            nstart, nend, nnum, nmult, ncur = parts[j]
            gap = s[end:nstart]
            if re.fullmatch(r"[\s,]*(और|aur|and|आणि)?[\s,]*", gap) and nmult < last_mult and nnum * nmult < last_mult:
                value += nnum * nmult
                last_mult = nmult if nmult > 1 else 1
                end = nend
                j += 1
            else:
                break
        candidates.append((int(round(value)), start, end))
        i = j
    found = [c for c in candidates if 1 <= c[0] <= 10**9]
    if not found:
        return None

    def score(c: tuple[int, int, int]) -> int:
        v, a, b = c
        sc = 0
        if _LOSS_AFTER.search(s[b:b + 40]) or _LOSS_BEFORE.search(s[max(0, a - 30):a]):
            sc += 2
        if _BALANCE_AFTER.search(s[b:b + 30]) or _BALANCE_BEFORE.search(s[max(0, a - 24):a]):
            sc -= 3
        return sc

    # payments told in sequence, none of them a balance: add them up
    if len(found) >= 2 and all(score(c) >= 0 for c in found):
        seq = all(_THEN.search(s[found[k][2]:found[k + 1][1]]) for k in range(len(found) - 1))
        if seq and len({c[0] for c in found}) == len(found):
            return sum(c[0] for c in found)
    return max(found, key=lambda c: (score(c), c[0]))[0]


def digit_string(text: str) -> str:
    """All digits in an utterance, with spoken digits converted, as one string.

    Used when Roko asked for a number (UTR, phone): "412 789 032 561", "चार एक दो ...",
    "double five" all become plain digits.
    """
    s = norm(text)
    out: list[str] = []
    repeat = 1
    for tok in re.findall(r"\d+|[\wऀ-ॿఀ-౿ಀ-೿]+", s):
        if tok.isdigit():
            out.append(tok * repeat if repeat > 1 and len(tok) == 1 else tok)
            repeat = 1
        elif tok in REPEATS:
            repeat = REPEATS[tok]
        elif tok in DIGIT_WORDS:
            out.append(str(DIGIT_WORDS[tok]) * repeat)
            repeat = 1
        else:
            repeat = 1
    return "".join(out)


def digit_runs(text: str) -> list[str]:
    """Separate runs of digits, joining groups spoken with spaces or dashes ("412 789")."""
    s = norm(text)
    s = re.sub(r"(?<=\d)[\s\-–,]+(?=\d)", "", s)
    return re.findall(r"\d+", s)


def _num(tok: str) -> Optional[float]:
    tok = tok.strip()
    if re.fullmatch(r"\d+(\.\d+)?", tok):
        return float(tok)
    if tok in FRACTIONS:
        return FRACTIONS[tok]
    if tok in WORD_NUMBERS:
        return float(WORD_NUMBERS[tok])
    return None


_EVENING = r"(शाम|शामको|रात|sham|shaam|raat|evening|night|संध्याकाळी|रात्री|pm|दोपहर|dopahar|afternoon|दुपारी)"
_MORNING = r"(सुबह|subah|morning|सकाळी|am)"


def parse_time(text: str, now: datetime) -> Optional[datetime]:
    """When the fraud happened, from phrases like "abhi", "aadha ghanta pehle", "6:10 baje"."""
    s = norm(text)
    s_num = _words_to_digits(s)
    day = now
    if re.search(r"\b(kal|yesterday|कल|काल)\b", s):
        day = now - timedelta(days=1)

    m = re.search(r"(\d+(?:\.\d+)?)\s*(मिनट|मिनिट\S*|minutes?|mins?|min)\s*(पहले|pehle|pahle|ago|पूर्वी|आधी|before)?", s_num)
    if m:
        return now - timedelta(minutes=float(m.group(1)))
    if re.search(r"(आधा घंटा|आधे घंटे|aadha ghanta|adha ghanta|half an hour|अर्धा तास|अर्ध्या तासा)", s):
        return now - timedelta(minutes=30)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(घंटे|घंटा|ghante|ghanta|hours?|hrs?|तास\S*)\s*(पहले|pehle|pahle|ago|पूर्वी|आधी|before)", s_num)
    if m:
        return now - timedelta(hours=float(m.group(1)))
    if re.search(r"(एक घंटा पहले|ek ghanta pehle|an hour ago|one hour ago|एक तासापूर्वी)", s):
        return now - timedelta(hours=1)

    m = re.search(r"\b(\d{1,2})[:.](\d{2})\b", s_num) or re.search(
        r"\b(\d{1,2})\s*(?:बजकर\s*(\d{1,2}))?\s*(?:मिनट\s*)?(बजे|baje|वाजता|वाजले|o'?clock|am|pm)", s_num)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) and m.group(2).isdigit() else 0
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            evening = re.search(_EVENING, s) is not None
            morning = re.search(_MORNING, s) is not None
            if evening and hour < 12:
                hour += 12
            t = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if not evening and not morning and hour < 12 and t + timedelta(hours=12) <= now + timedelta(minutes=5):
                # "6:10" said at 8 pm most likely means 6:10 pm
                t = t + timedelta(hours=12)
            if t > now + timedelta(minutes=5):
                t = t - timedelta(days=1) if hour >= 12 else t
            if t > now + timedelta(minutes=5):
                t = t - timedelta(hours=12)
            return t

    if re.search(r"\b(abhi|अभी|अभी अभी|just now|right now|now|आत्ता|आताच|आत्ताच|thodi der pehle|थोड़ी देर पहले|थोडी देर पहले)\b", s):
        return now - timedelta(minutes=2)
    return None

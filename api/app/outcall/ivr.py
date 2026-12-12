"""Reading a company's phone menu ("For English press 1") and choosing a key, in code.

Roko calls a bank or a shop on its published number and usually meets a recorded menu
before any person. Each prompt it hears is sorted into one of:
- human: a person answered ("Good morning, this is Priya, how may I help you?"): talk.
- hold: "Your call is important to us, please stay on the line": wait quietly.
- input: "Enter your 16-digit card number": Roko has no such number; look for a way past.
- menu: options with keys: pick the best one for the goal, or wait for the next prompt.

What counts as best, in order: the language Roko is speaking; a fraud or suspicious-message
desk (our question is about a suspicious message, and those desks answer fast); a customer
care executive; "other queries" or "more options". Never: blocking a card, balances,
loans, offers, or anything that would act on an account.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from ..numbers import norm

KEYS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
        "eight": "8", "nine": "9", "star": "*", "hash": "#", "pound": "#",
        "शून्य": "0", "एक": "1", "दो": "2", "तीन": "3", "चार": "4", "पांच": "5", "पाँच": "5", "छह": "6", "छः": "6",
        "सात": "7", "आठ": "8", "नौ": "9", "स्टार": "*", "हैश": "#",
        "ek": "1", "do": "2", "teen": "3", "char": "4", "paanch": "5", "chhe": "6", "saat": "7", "aath": "8", "nau": "9"}
KEY = r"(\d|zero|one|two|three|four|five|six|seven|eight|nine|star|hash|pound|शून्य|एक|दो|तीन|चार|पांच|पाँच|छह|छः|सात|आठ|नौ|स्टार|हैश)"
PRESS = r"(?:press|dial|key in|select|choose|दबाएं|दबाएँ|दबाइए|दबाये|दबायें|दबाएं।|dabaye|dabaiye|dabayen|dabaen)"

# "press 1 for English", "to report fraud press 2", "हिंदी के लिए 2 दबाएं", "Hindi ke liye 2 dabaiye"
PATTERNS = [
    re.compile(r"(?:press|dial|key in|select)\s+" + KEY + r"\s*(?:for|to)\s+([^.;:,।]+)"),
    re.compile(r"(?:for|to)\s+([^.;:,।]+?)\s*,?\s*(?:please\s+)?(?:press|dial|key in|select)\s+" + KEY),
    re.compile(r"([^.;:,।]+?)\s+(?:के लिए|ke liye|ke liye)\s+" + KEY + r"\s*" + PRESS),
    re.compile(KEY + r"\s*" + PRESS + r"\s+([^.;:,।]+?)\s+(?:के लिए|ke liye)"),
]

HUMAN = re.compile(r"how (may|can) i (help|assist)|my name is|this is \w+(?: \w+)? (speaking|here|from)|"
                   r"(main|मैं)\s+\S+\s+(bol|बोल)\s*(raha|rahi|रहा|रही)|aapki kya (madad|sahayata)|"
                   r"आपकी (क्या )?(मदद|सहायता)|kaise madad|कैसे मदद|good (morning|afternoon|evening)[, ]+(sir|madam|ma'am)|"
                   r"may i know (your|who)|kaun bol rahe|कौन बोल रहे|hello\??$|haan ji\??$|हाँ जी\??$|yes,? (sir|madam)|"
                   r"(please )?tell me|bataiye|bata dijiye|बताइए|बता दीजिए|what is your|aapka .{0,20}(kya|क्या)")
INPUT_VERB = re.compile(r"\benter\b|key in|say or enter|डालें|दर्ज करें|daalein|dalein|press")
HOLD = re.compile(r"call is important|please (hold|stay on the line|wait)|all (our )?(executives|agents|representatives|"
                  r"customer care officers) are (busy|currently)|next available|line par bane|लाइन पर बने|प्रतीक्षा करें|"
                  r"pratiksha karein|kripya pratiksha|connecting your call|transferring your call|we are connecting|"
                  r"aapki call .{0,20}(jod|transfer)|जोड़ रहे हैं|this call (may|will) be recorded")
INPUT = re.compile(r"enter (your|the)\s+.{0,30}(number|id|digits|pin|date of birth)|"
                   r"(account|card|mobile|customer|registered).{0,20}(number|id).{0,25}(enter|डालें|दर्ज करें|followed by)|"
                   r"(अपना|apna).{0,20}(खाता|अकाउंट|कार्ड|मोबाइल|account|card|mobile).{0,25}(नंबर|number).{0,20}(डालें|दर्ज|daalein|dalein)")

GOALS = [  # (score, pattern) for what Roko wants to reach
    (3, re.compile(r"fraud|unauthori[sz]ed|suspicious|phishing|scam|धोखाधड़ी|फ्रॉड|अनधिकृत|report.{0,20}(transaction|message|call)")),
    (2, re.compile(r"(customer (care|service|support) )?(executive|agent|representative|officer)|speak (to|with)|talk (to|with)|"
                   r"customer care|customer service|अधिकारी|प्रतिनिधि|बात करने|baat karne|executive se")),
    (1, re.compile(r"other (queries|services|options)|more options|any other|अन्य|anya|repeat|main menu")),
]
AVOID = re.compile(r"block|hotlist|balance|statement|loan|offer|new (card|account)|pin (generation|change)|green pin|"
                   r"cheque|mini statement|activate|deactivate|limit|emi|insurance|invest|बैलेंस|ब्लॉक|लोन|ऑफर")
# Money already gone: the card/UPI block desk is exactly where the customer needs to be.
AVOID_FRAUD = re.compile(r"balance|statement|loan|offer|new (card|account)|pin (generation|change)|green pin|"
                         r"cheque|mini statement|activate|limit|emi|insurance|invest|बैलेंस|लोन|ऑफर")
FRAUD_GOALS = [(3, re.compile(r"block|hotlist|lost|stolen|ब्लॉक|खो गया|चोरी"))] + GOALS
LANG_WORDS = {"en": re.compile(r"english|इंग्लिश|अंग्रेज़ी|अंग्रेजी"), "hi": re.compile(r"hindi|हिंदी|हिन्दी")}


@dataclass
class Prompt:
    kind: str                                   # human | hold | input | menu | other
    options: list[tuple[str, str]] = field(default_factory=list)   # (key, what it's for)


def _key(word: str) -> str:
    return word if word.isdigit() or word in ("*", "#") else KEYS.get(word, word)


def read(text: str) -> Prompt:
    s = norm(text).strip()
    opts: list[tuple[str, str]] = []
    for i, pat in enumerate(PATTERNS):
        for m in pat.finditer(s):
            a, b = m.group(1), m.group(2)
            key, what = (a, b) if i in (0, 3) else (b, a)
            key = _key(key.strip())
            if key and (key, what.strip()) not in opts:
                opts.append((key, what.strip()))
    if opts:
        return Prompt("menu", opts)
    if INPUT.search(s) and INPUT_VERB.search(s):
        return Prompt("input")          # "enter your account number" is a machine, even with "your"
    if HUMAN.search(s):
        return Prompt("human")
    if INPUT.search(s):
        return Prompt("input")
    if HOLD.search(s):
        return Prompt("hold")
    return Prompt("other")


def choose(p: Prompt, lang: str, done: set[str], purpose: str = "verify") -> Optional[tuple[str, str]]:
    """The key to press for this menu, or None to wait for more. `done` holds what was already chosen
    (e.g. "lang"), so a language menu isn't answered twice."""
    if p.kind != "menu":
        return None
    if "lang" not in done:
        for key, what in p.options:
            if LANG_WORDS.get(lang, LANG_WORDS["en"]).search(what):
                return key, "lang"
    avoid, goals = (AVOID_FRAUD, FRAUD_GOALS) if purpose == "fraud" else (AVOID, GOALS)
    best: Optional[tuple[int, str, str]] = None
    for key, what in p.options:
        if avoid.search(what):
            continue
        for score, pat in goals:
            if pat.search(what) and (best is None or score > best[0]):
                best = (score, key, what)
    if best:
        return best[1], best[2][:40]
    return None

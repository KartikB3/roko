"""Is this real? Rules every Indian can check a message against, decided by code.

Each rule says what it looked at, what it found and where the rule comes from. A rule
that finds a red flag makes the verdict "scam"; amber ones make it "suspicious"; a
message with nothing to check gets "need_more". Nothing here ever says a message is safe:
the best verdict is "no red flags", and Roko can then call the organisation itself.

Sources were read on 12 Dec 2026.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Optional
from urllib.parse import urlparse

from ..numbers import norm

SRC = {
    "bank_in": "https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12837",
    "series_1600": "https://www.trai.gov.in/sites/default/files/2025-11/Direction_19112025_0.pdf",
    # TRAI's own regulation (TCCCPR amendment, 12 Feb 2025) for the -P/-S/-T/-G suffixes, and a plain-language explainer.
    "sms_suffix": "https://www.trai.gov.in/sites/default/files/2025-02/Regulation_12022025.pdf",
    "sms_suffix_explained": "https://www.storyboard18.com/how-it-works/why-your-sms-now-looks-like-a-code-trais-new-message-format-explained-70270.htm",
    "digital_arrest": "https://www.deccanherald.com/india/amid-rise-in-digital-arrest-cases-indian-cyber-crime-coordination-centre-issues-advisory-for-citizens-3221509",
    "trai_sim": "https://trai.gov.in/sites/default/files/2025-04/PR_No.22of2025.pdf",
}

# ---------- organisations people are told a message comes from ----------
# tokens: words that name it in a message; official: its registrable domains (a domain ending
# in .bank.in is always a licensed bank's, .gov.in / .nic.in a government's).
BRANDS: dict[str, dict] = {
    "sbi": {"name": "State Bank of India", "kind": "bank", "dir": "sbi",
            "tokens": ["sbi", "state bank", "yono", "एसबीआई", "स्टेट बैंक", "स्टेट बँक", "ಎಸ್ಬಿಐ", "ಸ್ಟೇಟ್ ಬ್ಯಾಂಕ್", "ఎస్బీఐ", "స్టేట్ బ్యాంక్"],
            "official": ["sbi.co.in", "onlinesbi.sbi", "sbi.bank.in", "sbicard.com"]},
    "hdfc": {"name": "HDFC Bank", "kind": "bank", "dir": "hdfc", "tokens": ["hdfc", "एचडीएफसी", "ಎಚ್ಡಿಎಫ್ಸಿ", "హెచ్డీఎఫ్సీ"],
             "official": ["hdfcbank.com", "hdfc.bank.in", "hdfc.com"]},
    "icici": {"name": "ICICI Bank", "kind": "bank", "dir": "icici", "tokens": ["icici", "आईसीआईसीआई", "ಐಸಿಐಸಿಐ", "ఐసీఐసీఐ"],
              "official": ["icicibank.com", "icici.bank.in"]},
    "axis": {"name": "Axis Bank", "kind": "bank", "dir": "axis", "tokens": ["axis bank", "axisbank", "एक्सिस", "ಆಕ್ಸಿಸ್", "యాక్సిస్"],
             "official": ["axisbank.com", "axis.bank.in"]},
    "pnb": {"name": "Punjab National Bank", "kind": "bank", "dir": "pnb", "tokens": ["pnb", "punjab national", "पीएनबी"],
            "official": ["pnbindia.in", "pnb.bank.in"]},
    "kotak": {"name": "Kotak Mahindra Bank", "kind": "bank", "tokens": ["kotak", "कोटक"], "official": ["kotak.com", "kotak.bank.in"]},
    "bob": {"name": "Bank of Baroda", "kind": "bank", "dir": "bob", "tokens": ["bank of baroda", "baroda", "बड़ौदा", "बडौदा"],
            "official": ["bankofbaroda.in", "bankofbaroda.bank.in"]},
    "canara": {"name": "Canara Bank", "kind": "bank", "tokens": ["canara", "केनरा", "ಕೆನರಾ"], "official": ["canarabank.com", "canarabank.bank.in"]},
    "amazon": {"name": "Amazon", "kind": "shop", "tokens": ["amazon", "अमेज़न", "अमेजन", "ಅಮೆಜಾನ್", "అమెజాన్"],
               "official": ["amazon.in", "amazon.com", "amazonpay.in"]},
    "flipkart": {"name": "Flipkart", "kind": "shop", "dir": "flipkart", "tokens": ["flipkart", "फ्लिपकार्ट", "ಫ್ಲಿಪ್ಕಾರ್ಟ್", "ఫ్లిప్‌కార్ట్"],
                 "official": ["flipkart.com"]},
    "indiapost": {"name": "India Post", "kind": "post", "dir": "india_post",
                  "tokens": ["india post", "indiapost", "speed post", "post office", "इंडिया पोस्ट", "डाक", "ಅಂಚೆ", "తపాలా"],
                  "official": ["indiapost.gov.in"]},
    "fedex": {"name": "FedEx", "kind": "courier", "tokens": ["fedex", "फेडेक्स", "ಫೆಡೆಕ್ಸ್"], "official": ["fedex.com"]},
    "dhl": {"name": "DHL", "kind": "courier", "tokens": ["dhl"], "official": ["dhl.com", "dhl.co.in"]},
    "bluedart": {"name": "Blue Dart", "kind": "courier", "tokens": ["blue dart", "bluedart"], "official": ["bluedart.com"]},
    "delhivery": {"name": "Delhivery", "kind": "courier", "tokens": ["delhivery"], "official": ["delhivery.com"]},
    "dtdc": {"name": "DTDC", "kind": "courier", "tokens": ["dtdc"], "official": ["dtdc.in", "dtdc.com"]},
    "jio": {"name": "Jio", "kind": "telecom", "dir": "jio", "tokens": ["jio", "जियो", "ಜಿಯೋ", "జియో"], "official": ["jio.com"]},
    "airtel": {"name": "Airtel", "kind": "telecom", "dir": "airtel", "tokens": ["airtel", "एयरटेल", "ಏರ್ಟೆಲ್", "ఎయిర్టెల్"],
               "official": ["airtel.in", "airtel.com"]},
    "parivahan": {"name": "Parivahan (e-challan)", "kind": "gov",
                  "tokens": ["challan", "चालान", "parivahan", "परिवहन", "traffic fine", "ಚಲನ್", "చలాన్"],
                  "official": ["parivahan.gov.in"]},
    "incometax": {"name": "Income Tax Department", "kind": "gov",
                  "tokens": ["income tax", "incometax", "itr refund", "tax refund", "आयकर", "इनकम टैक्स", "ಆದಾಯ ತೆರಿಗೆ", "ఆదాయపు పన్ను",
                             "pan card", "पैन कार्ड", "nsdl"],
                  "official": ["incometax.gov.in", "incometaxindia.gov.in"]},
    "epfo": {"name": "EPFO", "kind": "gov", "tokens": ["epfo", "provident fund", "पीएफ"], "official": ["epfindia.gov.in"]},
    "uidai": {"name": "UIDAI (Aadhaar)", "kind": "gov", "tokens": ["aadhaar", "aadhar", "आधार", "uidai", "ಆಧಾರ್", "ఆధార్"],
              "official": ["uidai.gov.in"]},
    "irctc": {"name": "IRCTC", "kind": "travel", "tokens": ["irctc"], "official": ["irctc.co.in"]},
    "paytm": {"name": "Paytm", "kind": "payments", "tokens": ["paytm", "पेटीएम"], "official": ["paytm.com"]},
    "phonepe": {"name": "PhonePe", "kind": "payments", "tokens": ["phonepe", "phone pe", "फोनपे"], "official": ["phonepe.com"]},
    # Only their web addresses matter (lookalike links); no tokens, so mentioning them in a family message changes nothing.
    "whatsapp": {"name": "WhatsApp", "kind": "app", "tokens": [], "official": ["whatsapp.com", "whatsapp.net", "wa.me"]},
    "apple": {"name": "Apple", "kind": "app", "tokens": [], "official": ["apple.com", "icloud.com"]},
    "google": {"name": "Google", "kind": "app", "tokens": [], "official": ["google.com", "google.co.in"]},
    "microsoft": {"name": "Microsoft", "kind": "app", "tokens": [], "official": ["microsoft.com", "live.com", "outlook.com"]},
    "netflix": {"name": "Netflix", "kind": "app", "tokens": [], "official": ["netflix.com"]},
    "instagram": {"name": "Instagram", "kind": "app", "tokens": [], "official": ["instagram.com"]},
    "facebook": {"name": "Facebook", "kind": "app", "tokens": [], "official": ["facebook.com", "fb.com"]},
}
BANK_WORDS = ["bank", "बैंक", "बँक", "ಬ್ಯಾಂಕ್", "బ్యాంక్", "kyc", "केवाईसी", "net banking", "debit card", "credit card", "account block",
              "खाता", "ಖಾತೆ", "ఖాతా", "yono"]
GOV_WORDS = ["government", "सरकार", "sarkar", "challan", "चालान", "income tax", "aadhaar", "आधार", "ration", "राशन", "pm kisan",
             "पीएम किसान", "electricity board", "bijli vibhag", "बिजली विभाग", "police", "पुलिस", "ಸರ್ಕಾರ", "ప్రభుత్వ"]
UTILITY_WORDS = ["electricity", "bijli", "बिजली", "light bill", "power cut", "disconnect", "gas connection", "गैस कनेक्शन", "वीज", "ಕರೆಂಟ್", "ವಿದ್ಯುತ್", "కరెంట్", "విద్యుత్"]

SHORTENERS = {"bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "t.ly", "rb.gy", "shorturl.at", "tiny.cc", "ow.ly", "rebrand.ly",
              "t.co", "goo.su", "u.to", "s.id", "bitly.ws", "short.gy"}
RISKY_TLDS = {"top", "xyz", "icu", "click", "live", "shop", "buzz", "rest", "cyou", "vip", "sbs", "cfd", "monster", "quest",
              "lol", "bond", "work", "support", "help", "info", "online", "site", "website", "win", "loan"}
def real_site(brand: str) -> str:
    """The site to name for a brand: a bank's .bank.in address (RBI's rule) when it has one."""
    official = BRANDS[brand]["official"]
    return next((d for d in official if d.endswith(".bank.in")), official[0])


TWO_PART = {"co.in", "gov.in", "nic.in", "bank.in", "fin.in", "org.in", "net.in", "ac.in", "edu.in", "res.in", "firm.in",
            "gen.in", "ind.in", "co.uk", "com.au", "co.za", "com.sg", "com.br"}

# ---------- reading the message ----------

SPOKEN = [(r"\s+(dot|डॉट|ಡಾಟ್|డాట్)\s+", "."), (r"\s+(dash|hyphen|डैश|ಡ್ಯಾಶ್|డాష్)\s+", "-"),
          (r"\s+(slash|स्लैश|ಸ್ಲ್ಯಾಶ್|స్లాష్)\s+", "/"), (r"\s+(at the rate|at)\s+(?=\w+\s*(dot|\.))", "@")]
URL_RE = re.compile(r"(?i)\b((?:https?://)?(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,24}|\d{1,3})(?::\d+)?(?:/[^\s\"'<>]*)?)")
HEADER_RE = re.compile(r"\b([A-Z]{2})-([A-Za-z0-9]{3,9})(?:-([PSTG]))?\b")
PHONE_RE = re.compile(r"(?<!\d)(\+?\d[\d\s-]{8,15}\d)(?!\d)")
UPI_RE = re.compile(r"\b[\w.\-]{2,64}@[a-zA-Z]{2,32}\b")


@dataclass
class Found:
    text: str
    links: list[dict] = field(default_factory=list)      # {url, host, domain, tld, path}
    phones: list[str] = field(default_factory=list)
    header: Optional[dict] = None                         # {op, code, suffix}
    sender_phone: Optional[str] = None
    caller: Optional[str] = None
    upi: list[str] = field(default_factory=list)
    brands: list[str] = field(default_factory=list)
    claims_bank: bool = False
    claims_gov: bool = False
    claims_utility: bool = False


def registrable(host: str) -> tuple[str, str]:
    """('sbi-kyc.in', 'in') for 'www.sbi-kyc.in'; ('hdfc.bank.in', 'bank.in') for 'netbanking.hdfc.bank.in'."""
    parts = host.lower().strip(".").split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_PART:
        return ".".join(parts[-3:]), ".".join(parts[-2:])
    return ".".join(parts[-2:]), parts[-1]


def spoken_to_text(text: str) -> str:
    s = " " + text + " "
    for pat, rep in SPOKEN:
        s = re.sub(pat, rep, s, flags=re.I)
    return s.strip()


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def _indian_mobile(d: str) -> bool:
    d = d[-12:]
    if d.startswith("91") and len(d) == 12:
        d = d[2:]
    return len(d) == 10 and d[0] in "6789"


def extract(text: str, sender: str = "", caller: str = "") -> Found:
    raw = spoken_to_text(text or "")
    f = Found(text=raw)
    s = norm(raw)
    for m in URL_RE.finditer(raw):
        u = m.group(1).rstrip(".,;:!?)")
        if "@" in raw[max(0, m.start() - 1):m.start()]:
            continue                                       # the part after @ in a UPI ID or email
        if raw[m.end():m.end() + 1] == "@" and "://" not in u:
            continue                                       # the part before @ in a UPI ID (ramesh.k@okaxis) or email
        if re.fullmatch(r"[\d.]+", u) and u.count(".") != 3:
            continue                                       # "Rs. 2.5" and the like
        if re.fullmatch(r"(?i)(rs|no|a\.m|p\.m|mr|dr|st)\.\w*", u):
            continue
        p = urlparse(u if "://" in u else "http://" + u)
        host = (p.hostname or "").lower()
        if not host or "." not in host:
            continue
        dom, tld = registrable(host)
        if tld.split(".")[-1].isdigit() and not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", host):
            continue
        f.links.append({"url": u, "host": host, "domain": dom, "tld": tld, "path": p.path or "",
                        "https": u.lower().startswith("https://")})
    hm = HEADER_RE.search(sender or "") or HEADER_RE.search(raw)
    if hm:
        f.header = {"op": hm.group(1), "code": hm.group(2), "suffix": hm.group(3)}
    sd = _digits(sender or "")
    if sd and len(sd) >= 10:
        f.sender_phone = sd
    cd = _digits(caller or "")
    if cd and len(cd) >= 4:
        f.caller = cd
    for m in PHONE_RE.finditer(raw):
        d = _digits(m.group(1))
        if 10 <= len(d) <= 13 and d not in f.phones:
            f.phones.append(d)
    f.upi = [u for u in UPI_RE.findall(raw) if "." not in u.split("@")[1]]
    for bid, b in BRANDS.items():
        if any(t in s for t in b["tokens"]) or any(bid in l["domain"] for l in f.links):
            f.brands.append(bid)
    f.claims_bank = any(BRANDS[b]["kind"] == "bank" for b in f.brands) or any(w in s for w in BANK_WORDS)
    f.claims_gov = any(BRANDS[b]["kind"] == "gov" for b in f.brands) or any(w in s for w in GOV_WORDS)
    f.claims_utility = any(w in s for w in UTILITY_WORDS)
    return f


# ---------- the checks ----------

@dataclass
class Check:
    id: str
    label: str            # what was checked, for the screen
    status: str           # fail | warn | pass | skip
    detail: str           # what was found
    source: Optional[str] = None
    weight: int = 0       # 0 info, 1 amber, 2 red
    data: dict = field(default_factory=dict)   # values the spoken reason needs ({brand}, {days})
    also: list = field(default_factory=list)   # further sources, such as a plain-language explainer

    def __post_init__(self):
        if self.source == SRC["sms_suffix"] and not self.also:
            self.also = [SRC["sms_suffix_explained"]]

    def public(self) -> dict:
        return asdict(self)


LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})


def _edit1(a: str, b: str) -> bool:
    """True if a and b differ by at most one edit (a typo-squat like flipkarrt / arnazon)."""
    if a == b or abs(len(a) - len(b)) > 1:
        return a == b
    if len(a) > len(b):
        a, b = b, a
    i = j = d = 0
    while i < len(a) and j < len(b):
        if a[i] != b[j]:
            d += 1
            if d > 1:
                return False
            if len(a) == len(b):
                i += 1
            j += 1
        else:
            i += 1
            j += 1
    return d + (len(b) - j) <= 1


def official_for(domain: str) -> Optional[str]:
    """The brand whose own site this is, if any."""
    for bid, b in BRANDS.items():
        if domain in b["official"]:
            return bid
    if domain.endswith(".sbi") or domain == "sbi":
        return "sbi"
    return None


def lookalike_of(domain: str) -> Optional[str]:
    """The brand a domain imitates: sbi-kyc-update.in, hdfcbank-secure.top, flipkarrt.com, arnazon.in."""
    if official_for(domain) or domain.endswith(".bank.in") or domain.endswith(".gov.in") or domain.endswith(".nic.in"):
        return None
    label = domain.split(".")[0]
    plain = label.translate(LEET).replace("rn", "m").replace("vv", "w")
    for bid, b in BRANDS.items():
        names = {o.split(".")[0] for o in b["official"]} | {bid}
        for n in names:
            if len(n) >= 3 and (n in plain.replace("-", "") or n in plain.split("-")):
                return bid
            if len(n) >= 6 and _edit1(plain, n):
                return bid
    if re.search(r"(^|[-.])(gov|govt|sarkar)([-.]|$)", domain):
        return "gov"
    return None


SECRET = r"(\botp\b|ओटीपी|ಒಟಿಪಿ|ఓటీపీ|\bpin\b|\bcvv\b|password|पासवर्ड)"
ASK = r"(share|bata|batao|batana|bataiye|bata do|bhejo|bhej do|send|tell|forward|read out|dijiye|बताओ|बताइए|बता दो|भेजो|भेज दो|ಹೇಳಿ|ಕಳುಹಿಸಿ|చెప్పండి|పంపండి)"
NEG = r"(do not|don't|dont|never|not to|mat|na|nahi|नहीं|मत|न|ಬೇಡ|ಮಾಡಬೇಡಿ|వద్దు|చెప్పకండి|ಹೇಳಬೇಡಿ)"


CODE_SENT = r"(\d[- ]?digit (verification |security )?code|code (that was |that came |which came )?(sent|received|aaya)|code you (just )?(got|received))"


def asks_for_secret(s: str) -> bool:
    """Someone asking you for an OTP, PIN, CVV or password, not a bank delivering one or warning you."""
    if not (re.search(SECRET, s) or re.search(CODE_SENT, s)) or not re.search(ASK, s):
        return False
    delivered = re.search(r"(otp|code|ओटीपी).{0,40}\b\d{4,8}\b|\b\d{4,8}\b.{0,40}(otp|code|ओटीपी)", s)
    for m in re.finditer(ASK, s):
        around = s[max(0, m.start() - 25): m.end() + 12]
        if re.search(NEG + r"\W+(\w+\W+)?" + ASK, around) or re.search(ASK + r"\W+(\w+\W+)?" + NEG + r"\b", around) \
                or re.search(r"(with|to) (anyone|no one|nobody|anybody)|kisi ko|किसी को|ಯಾರಿಗೂ|ఎవరికీ", around):
            continue                                   # "do not share it with anyone", "kisi ko mat bataiye"
        if delivered and re.search(r"driver|rider|delivery (partner|agent|executive)|at (the )?(counter|store|branch)", s):
            continue                                   # a ride or delivery code you're meant to give in person
        if delivered and not re.search(r"(call|whatsapp|reply|sms|send).{0,30}(this|the|our|below|given) (number|link|executive|officer)|to (this|our) number|पर भेज|नंबर पर", s):
            continue                                   # an OTP message itself, not someone asking for it
        return True
    return False


PERSONAL_HANDLES = {"ybl", "ibl", "axl", "okaxis", "okhdfcbank", "okicici", "oksbi", "paytm", "apl", "upi", "waicici",
                    "wahdfcbank", "waaxis", "wasbi", "kotak", "axisbank", "icici", "sbi", "hdfcbank", "fbl", "ikwik", "freecharge"}
CLAIMS_OFFICIAL = r"electricity|bijli|bescom|msedcl|mahavitaran|board|govt|government|police|court|income tax|refund|customs|kyc|bank|sbi|hdfc|icici|axis|rbi|npci|support|helpdesk|customer care"


def upi_links(text: str) -> list[dict]:
    """upi://pay?pa=...&pn=...&am=... links (from a QR the browser decoded, or pasted)."""
    from urllib.parse import parse_qs, unquote, urlparse as _u
    out = []
    for m in re.finditer(r"upi://[^\s\"'<>]+", text or "", re.I):
        q = parse_qs(_u(m.group(0)).query)
        pa = unquote(q.get("pa", [""])[0]).strip()
        if pa:
            out.append({"pa": pa, "pn": unquote(q.get("pn", [""])[0]).strip(), "am": q.get("am", [""])[0].strip(),
                        "collect": m.group(0).lower().startswith("upi://collect")})
    return out


def upi_qr_checks(q: dict, s: str) -> list[Check]:
    pa, pn, am = q["pa"], q["pn"], q["am"]
    out: list[Check] = []
    pays = f"Scanning this pays {'₹' + am + ' ' if am else ''}to the UPI ID {pa}" + (f", which shows the name \"{pn}\"" if pn else "") + "."
    out.append(Check("upi_qr", "QR code", "warn" if am else "pass",
                     pays + " A QR only ever sends money from you; it can never bring money in." +
                     (" The amount is filled in for you: check it before you enter your PIN." if am else ""), weight=1 if am else 0))
    handle = pa.split("@")[-1].lower()
    if pn and re.search(CLAIMS_OFFICIAL, pn.lower()) and handle in PERSONAL_HANDLES and not re.search(CLAIMS_OFFICIAL, pa.split("@")[0].lower()):
        out.append(Check("upi_name_mismatch", "QR code", "fail",
                         f"The QR shows the name \"{pn}\", but it pays a personal-looking UPI ID ({pa}). Offices and banks collect payments "
                         "on their own app or site, not through a QR someone sends you.", weight=2))
    if re.search(r"receive|refund|cashback|prize|reward|milega|मिलेगा|paane|credit ho", s):
        out.append(Check("upi_pin_receive", "What it asks", "fail",
                         "It says you'll receive money by scanning a QR. Scanning a QR and entering your PIN only ever sends money out.", weight=2))
    return out


def run(f: Found) -> list[Check]:
    out: list[Check] = []
    s = norm(f.text)

    # Links
    for l in f.links:
        dom, tld, host = l["domain"], l["tld"], l["host"]
        own = official_for(dom)
        fake = lookalike_of(dom)
        if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", host):
            out.append(Check("ip_link", f"Link {host}", "fail", "The link is a bare number address, not a named website. Real organisations never send these.", weight=2))
            continue
        if l["path"].lower().endswith(".apk") or ".apk" in l["url"].lower():
            out.append(Check("apk", f"Link {host}", "fail", "The link downloads an app file (.apk). Banks, couriers and government offices never send apps by message: installing one can hand your phone to a stranger.", weight=2))
        is_file = tld == "apk"
        sub = host[: -len(dom)].rstrip(".") if host.endswith(dom) else ""
        hidden = next((b for b in BRANDS if sub and any(o in sub for o in BRANDS[b]["official"])), None)
        if sub and not own and (hidden or re.search(r"(^|\.)(gov|nic|bank)\.in(\.|$)", sub)):
            who = BRANDS[hidden]["name"] if hidden else "an official site"
            out.append(Check("subdomain_trick", f"Link {host}", "fail",
                             f"The address starts like {who}, but the real website is {dom}: everything before it is decoration anyone can add.",
                             weight=2))
            fake = None
        if fake and fake != "gov" and not is_file and not hidden:
            out.append(Check("lookalike", f"Link {dom}", "fail",
                             f"The link only looks like {BRANDS[fake]['name']}: its real site is {real_site(fake)}, not {dom}.", weight=2,
                             data={"brand": BRANDS[fake]["name"]}))
        elif fake == "gov":
            out.append(Check("fake_gov", f"Link {dom}", "fail", f"{dom} pretends to be a government site. Indian government sites end in .gov.in or .nic.in.", weight=2))
        if f.claims_bank and not own and tld != "bank.in" and dom not in SHORTENERS and fake is None:
            out.append(Check("bank_in", f"Link {dom}", "fail",
                             f"The message is about a bank, but {dom} is not a bank's site. Since 31 Oct 2025 RBI has made every Indian bank use a .bank.in address.",
                             SRC["bank_in"], 2))
        if tld == "bank.in":
            out.append(Check("bank_in", f"Link {dom}", "pass", f"{dom} ends in .bank.in, a name only licensed Indian banks can get.", SRC["bank_in"]))
        if f.claims_gov and not own and tld not in ("gov.in", "nic.in") and fake is None and dom not in SHORTENERS:
            gov_brand = next((b for b in f.brands if BRANDS[b]["kind"] == "gov"), None)
            if gov_brand or any(w in s for w in ("challan", "चालान", "refund", "aadhaar", "आधार")):
                out.append(Check("gov_link", f"Link {dom}", "fail",
                                 f"The message claims to be from the government, but {dom} is not a .gov.in site.", weight=2))
        if own:
            out.append(Check("official", f"Link {dom}", "pass", f"{dom} is {BRANDS[own]['name']}'s own website."))
        if dom in SHORTENERS:
            out.append(Check("short_link", f"Link {host}", "warn", "A short link hides where it really goes. Real banks and offices don't hide their address.", weight=1))
        elif tld.split(".")[-1] in RISKY_TLDS and not own:
            out.append(Check("risky_tld", f"Link {dom}", "warn", f".{tld} addresses are cheap and common in scam messages; no Indian bank or office uses them.", weight=1))

    # Who sent it
    if f.header:
        suf = f.header["suffix"]
        name = f"{f.header['op']}-{f.header['code']}" + (f"-{suf}" if suf else "")
        if suf == "P" and (f.claims_bank or "kyc" in s or "block" in s or "band" in s):
            out.append(Check("header_p", f"Sender {name}", "warn",
                             "It came from a promotional header (-P). Account alerts come from -S or -T headers, not promotional ones.",
                             SRC["sms_suffix"], 1))
        elif suf in ("S", "T", "G"):
            out.append(Check("header", f"Sender {name}", "pass",
                             {"S": "A registered service header.", "T": "A registered transactional header.", "G": "A registered government header."}[suf],
                             SRC["sms_suffix"]))
    if f.sender_phone and not (f.claims_bank or f.claims_gov or f.brands or f.claims_utility) and \
            not (f.sender_phone.startswith("91") or len(f.sender_phone) == 10):
        out.append(Check("sender_intl", "Sender +" + f.sender_phone, "warn",
                         "It came from an international number.", weight=1))
    if f.sender_phone and (f.claims_bank or f.claims_gov or f.brands or f.claims_utility):
        intl = not (f.sender_phone.startswith("91") or len(f.sender_phone) == 10)
        out.append(Check("sender_mobile", "Sender " + ("+" if intl else "") + f.sender_phone[-10:], "fail",
                         "It came from an ordinary phone number. Banks, companies and government offices in India send SMS from registered names like AX-SBIBNK-T, never from a personal number.",
                         SRC["sms_suffix"], 2))
    if f.caller:
        c = f.caller[-10:] if len(f.caller) >= 10 else f.caller
        if f.caller.startswith("1600") or c.startswith("1600"):
            out.append(Check("caller_1600", f"Caller {f.caller}", "pass", "1600 numbers are reserved for banks, insurers and government service calls.", SRC["series_1600"]))
        elif f.claims_bank and _indian_mobile(f.caller):
            out.append(Check("caller_mobile", f"Caller {c}", "fail",
                             "A bank called from an ordinary mobile number. Since 1 Jan 2026 TRAI requires banks to make service and transaction calls from 1600-series numbers.",
                             SRC["series_1600"], 2))
        elif not f.caller.startswith("91") and len(f.caller) > 10 and not f.caller.startswith("0"):
            out.append(Check("caller_intl", f"Caller +{f.caller}", "warn", "An international number. Indian banks and offices don't call you from abroad.", weight=1))
        elif f.caller.startswith("140"):
            out.append(Check("caller_140", f"Caller {f.caller}", "warn", "140 numbers are for promotional calls only, never for your account.", weight=1))

    # Numbers in the message
    mobiles = [p for p in f.phones if _indian_mobile(p)]
    if mobiles and (f.claims_bank or f.claims_gov or f.claims_utility or f.brands) and re.search(
            r"call|contact|whatsapp|संपर्क|कॉल|फोन|फ़ोन|ಕರೆ|ಕಾಲ್|కాల్|ఫోన్", s):
        out.append(Check("call_mobile", "Number " + mobiles[0][-10:], "fail",
                         "It asks you to call a personal mobile number. Real offices give their official helpline, not an officer's own phone.", weight=2))

    # What it asks for
    if asks_for_secret(s):
        out.append(Check("asks_otp", "What it asks", "fail", "It asks for an OTP, PIN or CVV. No real bank, company or officer ever asks for these.", weight=2))
    if re.search(r"(enter|daalo|dalo|डालो|डालें|ನಮೂದಿಸಿ|ఎంటర్).{0,30}(upi )?pin.{0,40}(receive|paane|पाने|प्राप्त|refund|cashback)", s) or \
            re.search(r"(receive|get|paane).{0,30}(money|paise|refund|cashback).{0,40}(enter|daalo).{0,10}pin", s):
        out.append(Check("upi_pin_receive", "What it asks", "fail", "It says to enter your UPI PIN to receive money. A PIN is only ever needed to send money, never to receive it.", weight=2))
    if not any(c.id == "upi_pin_receive" for c in out) and (
            re.search(r"pin.{0,15}(daal|dal|enter|डाल|ಹಾಕಿ|ఎంటర్).{0,80}(cashback|milega|milenge|मिलेगा|मिलेंगे|receive|refund|paane|credit)", s)
            or re.search(r"(scan|स्कैन).{0,25}qr.{0,80}(receive|milega|milenge|मिलेगा|cashback|paane|credit ho)", s)):
        out.append(Check("upi_pin_receive", "What it asks", "fail", "It says to enter your UPI PIN, or scan a QR, to receive money. A PIN or a QR is only ever needed to send money, never to receive it.", weight=2))
    for q in upi_links(f.text):
        out.extend(upi_qr_checks(q, s))
    if re.search(r"anydesk|teamviewer|quick ?support|airdroid|rustdesk|screen ?share|स्क्रीन शेयर", s):
        out.append(Check("remote_app", "What it asks", "fail", "It asks you to install a screen-sharing app. That lets a stranger see and use your phone.", weight=2))
    if re.search(r"digital arrest|डिजिटल अरेस्ट|ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್|డిజిటల్ అరెస్ట్|டிஜிட்டல் (கைது|அரெஸ்ட்)|ডিজিটাল (অ্যারেস্ট|গ্রেফতার|গ্রেপ্তার)", s) or (
            re.search(r"cbi|सीबीआई|\bed\b|customs|कस्टम|police|पुलिस|ಪೊಲೀಸ್|పోలీస్|போலீஸ்|காவல்|சிபிஐ|পুলিশ|সিবিআই", s) and re.search(r"video call|वीडियो कॉल|arrest|अरेस्ट|warrant|वारंट|ವಿಡಿಯೋ|వీడియో|வீடியோ|கைது|ভিডিও|গ্রেফতার|গ্রেপ্তার", s)):
        out.append(Check("digital_arrest", "What it claims", "fail", "Police, CBI, customs and courts never arrest anyone on a video call. There is no such thing as a digital arrest.",
                         SRC["digital_arrest"], 2))
    prize = re.search(r"lottery|लॉटरी|lucky draw|kbc|केबीसी|you have won|(number|you) won|jeet|जीत|inaam|इनाम|prize|ಲಾಟರಿ|ಬಹುಮಾನ|లాటరీ|బహుమతి", s)
    loan = re.search(r"loan.{0,40}(pre-?approved|approved|sanctioned|disburs)|(pre-?approved|instant) loan|लोन.{0,30}(मंज़ूर|मंजूर|approved)", s)
    job = re.search(r"shortlisted|selected for|joining (kit|fee)|offer letter|job offer|नौकरी", s)
    pay = re.search(r"fee|फीस|शुल्क|charge|processing|registration|\btax|\bgst\b|pehle|पहले|आधी|deposit|joining kit|ಶುಲ್ಕ|ಫೀಸ್|ఫీజు", s)
    no_fee = re.search(r"no (processing |registration |joining )?(fee|charge)|never pay|not charged|free of (cost|charge)|कोई (शुल्क|फीस) नहीं", s)
    if (prize or loan or job) and pay and not no_fee:
        what = "a prize" if prize else "a loan" if loan else "a job"
        out.append(Check("pay_first", "What it asks", "fail",
                         f"It promises {what} but asks you to pay first. A real prize, loan or job never costs money to collect.", weight=2))
    if re.search(r"\d+(\.\d+)?\s?% (daily|per day|every day|a day|roz|रोज़|रोज)|daily (return|profit)s? of|roz ka \d+\s?%|guaranteed.{0,20}(return|profit|income)|\d{3,}% (return|profit)|double your money|paisa double|crypto.{0,60}(return|profit|earn)|trading.{0,40}(guaranteed|vip|signals)", s):
        out.append(Check("investment", "What it offers", "fail",
                         "It promises guaranteed or huge returns. No real investment can guarantee them; these groups take deposits and vanish.", weight=2))
    if re.search(r"new number|naya number|नया नंबर|नवीन नंबर|phone (got |was )?(lost|stolen|broke)|phone (kho|chori|toot)|फ़ोन (खो|चोरी)|फोन (खो|चोरी)", s) and \
            re.search(r"send|bhej|भेज|transfer|gpay|google pay|phonepe|paytm|upi|₹|\brs\b|paise|पैसे|money", s):
        out.append(Check("new_number", "What it asks", "fail",
                         "Someone says they're family or a friend on a new number and asks for money. Call them on the number you already have before sending anything.", weight=2))
    money_ask = r"send|bhej|भेज|transfer|gpay|google pay|phonepe|paytm|upi|₹|\brs\b|\d{4,}|\d{1,3},\d{3}|paise|पैसे|money|ಹಣ|ಕಳುಹಿಸ|డబ్బు|పంప|பணம்|அனுப்ப|টাকা|পাঠা"
    fam_word = re.search(r"\b(mummy|mumma|mom|maa|papa|dad|daddy|beta|beti|bhaiya|didi)\b|मम्मी|माँ|मां|पापा|बेटा|बेटी|भैया|दीदी", s)
    to_this_number = re.search(r"(is|iss|this|naye|new|दूसरे|इस|नए|नये) ?(number|नंबर|नम्बर)|is number pe|इस नंबर पर", s)
    family_this_number = bool(fam_word and to_this_number and re.search(r"bhej|भेज|send|transfer|\d{4,}|\d{1,3},\d{3}|हज़ार|हजार|hazaar|hazar", s))
    if re.search(r"\b(mummy|mumma|mom|maa|papa|dad|daddy|beta|beti|bhai|bhaiya|didi|son|daughter|brother|sister|uncle|aunty)\b|"
                 r"मम्मी|माँ|मां|पापा|बेटा|बेटी|भैया|भाई|दीदी|आई|बाबा|ಅಮ್ಮ|ಅಪ್ಪ|ಮಗ|అమ్మ|నాన్న|కొడుకు|அம்மா|அப்பா|மகன்|মা|বাবা|ছেলে", s) and \
            re.search(r"accident|एक्सिडेंट|ऐक्सीडेंट|ऐक्सिडेंट|एक्सीडेंट|अक्सीडेंट|से डार्ट|हादसा|hospital|police station|thane|thana|lock.?up|jail|arrested|emergency|operation|"
                      r"एक्सीडेंट|दुर्घटना|अस्पताल|हॉस्पिटल|थाने|थाना|पुलिस स्टेशन|जेल|अपघात|दवाखान|ರಸ್ತೆ ಅಪಘಾತ|ಅಪಘಾತ|ಆಸ್ಪತ್ರೆ|ಠಾಣೆ|"
                      r"ప్రమాదం|ఆసుపత్రి|హాస్పిటల్|స్టేషన్|விபத்து|மருத்துவமனை|ஸ்டேஷன்|দুর্ঘটনা|হাসপাতাল|থানা", s) and re.search(money_ask, s) or family_this_number:
        out.append(Check("family_emergency", "What it claims", "fail",
                         "Someone says they're your family in trouble (an accident, hospital, police station) and asks for money. "
                         "This is a common scam: call that person on the number you already have before sending anything.", weight=2))
    if re.search(r"(private|nude|intimate|obscene|personal|mms).{0,12}(video|photo|pic|clip)|अश्लील|प्राइवेट (वीडियो|फोटो)|न्यूड|"
                 r"video (viral|leak)|(viral|leak|upload).{0,20}(video|photo)|वीडियो वायरल", s) and \
            re.search(r"pay|send|bhej|भेज|transfer|₹|\brs\b|\d{4,}|contacts|family|सबको|viral|वायरल|leak|upload", s):
        out.append(Check("sextortion", "What it threatens", "fail",
                         "It threatens to share a private video or photo unless you pay. Don't pay: paying never ends it. "
                         "Report it at cybercrime.gov.in or on 1930; you are not the one in trouble.", weight=2))
    if re.search(r"unfreeze|un-?freeze|unblock|reactivat|re-?activat|अनफ्रीज|फ्रीज हटा|फ्रीज़ हटा|चालू कर|खाता खोल", s) and \
            re.search(r"deposit|pay|fee|charge|jama|जमा|transfer|भेज|bhej|₹|\brs\b|\d{4,}", s) and \
            re.search(r"rbi|आरबीआई|reserve bank|frozen|freeze|फ्रीज|blocked|suspend|बंद|account|खाता", s):
        out.append(Check("unfreeze_deposit", "What it asks", "fail",
                         "It asks you to pay or deposit money to unfreeze an account. RBI and banks never ask for a deposit to unfreeze anything: "
                         "a frozen account is sorted out at your branch, for free.", weight=2))
    # Army impersonation (13 Dec, from people at the venue): "I'm from the Indian Army, deployed, send money", and the
    # marketplace version "army officer, posted far away, pay to receive / CSD canteen / transfer charges".
    if re.search(r"\b(army|indian army|military|jawan|fauji|faujee|crpf|bsf|cisf|itbp|defen[cs]e personnel|army officer|colonel|major sahab)\b|"
                 r"सेना|आर्मी|फौजी|फ़ौजी|जवान|ಸೇನೆ|ಯೋಧ|సైన్యం|ఆర్మీ|ராணுவ|সেনা", s) and \
            re.search(r"posted|posting|deployed|deploy|transfer|border|camp|canteen|\bcsd\b|duty|tainat|तैनात|पोस्टिंग|ड्यूटी|बॉर्डर|कैंप|"
                      r"advance|scan|qr|to receive|receive (the )?payment|urgent|emergency|jaldi|जल्दी", s) and \
            re.search(money_ask + r"|pay|payment|qr|scan|advance", s):
        out.append(Check("army_impersonation", "Who it claims to be", "fail",
                         "Someone says they're in the Army or another armed force, posted far away, and asks for money, an advance or a QR "
                         "payment. This is a common scam: a real soldier doesn't need you to pay to receive money. Call the person on a number "
                         "you already know, or meet them.", weight=2))
    if re.search(r"task|like (and|&) subscribe|youtube like|rating task|part.?time job|work from home.{0,30}(earn|₹|rs)|daily income", s) and re.search(
            r"earn|kamao|कमाओ|₹|rs\.?|income|commission", s):
        out.append(Check("task_job", "What it offers", "fail", "Paid 'tasks' like liking videos are a known trap: small payouts first, then you're asked to invest and the money is gone.", weight=2))
    if re.search(r"sent by mistake|by mistake|galti se|गलती से|wrong transfer|return (the |it|my )?money|paise wapas|wapas kar|return it", s) and \
            re.search(r"upi|₹|rs|paise|पैसे|money|\d{1,3},\d{3}|account|खाते", s):
        to_someone = bool(f.upi or [p for p in f.phones if _indian_mobile(p)] or f.sender_phone)
        out.append(Check("mistake_refund", "What it asks", "fail" if to_someone else "warn",
                         "'I sent you money by mistake, please return it' is a common trick: the 'credit' message is usually fake. "
                         "Check your bank app yourself; if money really came, your bank can reverse it.",
                         weight=2 if to_someone else 1))
    if not any(c.id == "apk" for c in out) and re.search(r"\.apk\b|apk file|एपीके", s):
        out.append(Check("apk", "What it sends", "fail", "It sends an app file (.apk). Banks, couriers and government offices never send apps by message: installing one can hand your phone to a stranger.", weight=2))
    if re.search(r"fedex|dhl|courier|parcel|package|पार्सल|कूरियर|ಪಾರ್ಸೆಲ್|ಕೊರಿಯರ್|పార్సిల్|కొరియర్", s) and \
            re.search(r"drugs|narcotic|passports|illegal|contraband|ड्रग्स|नशीले|ಡ್ರಗ್ಸ್|డ్రగ్స్", s):
        out.append(Check("courier_drugs", "What it claims", "fail",
                         "'Your parcel has drugs, the police will call you' is how digital-arrest scams begin. Couriers don't do this, and police don't question anyone over a call.",
                         SRC["digital_arrest"], 2))
    if f.claims_utility and re.search(r"tonight|today|will be cut|cut at \d|आज रात|aaj raat|9[:.]30|disconnect|kat jayega|कट जाएगा|ಇವತ್ತು|ఈ రోజు|ఈరోజు", s) and (
            mobiles or f.links):
        out.append(Check("utility_tonight", "What it claims", "fail", "Electricity boards don't cut power overnight by SMS and ask you to call an officer or open a link. Pay only on your board's own app or site.", weight=2))
    if re.search(r"sim.{0,30}(block|band|बंद|deactivat)|number.{0,20}(block|band|बंद)", s) and re.search(r"trai|ट्राई|dot|telecom|दूरसंचार", s):
        out.append(Check("trai_sim", "What it claims", "fail", "TRAI and the telecom department never call or message anyone to block a SIM.", SRC["trai_sim"], 2))
    if re.search(r"within \d+ (hours|hrs|minutes)|turant|तुरंत|immediately|today itself|आज ही|last chance|blocked today|24 hours", s):
        out.append(Check("urgency", "How it talks", "warn", "It rushes you. Scams push you to act before you can think or check.", weight=1))
    seen, unique = set(), []
    for c in out:                                      # one line per finding, however many rules spotted it
        if (c.id, c.label) not in seen:
            seen.add((c.id, c.label))
            unique.append(c)
    return unique


def verdict(checks: list[Check], f: Found) -> str:
    if any(c.weight >= 2 and c.status == "fail" for c in checks):
        return "scam"
    if any(c.weight == 1 for c in checks):
        return "suspicious"
    if not (f.links or f.header or f.sender_phone or f.caller or f.phones or upi_links(f.text)):
        return "need_more"       # only a name to go on: nothing in the message itself to check
    return "no_red_flags"

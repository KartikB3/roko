"""Asking Roko to switch language ("English mein baat karo", "let's talk in Kannada"), and spotting
English that a Hindi transcriber wrote in Devanagari ("हेलो माय सैलरी")."""
from __future__ import annotations

import re
from typing import Optional

NAMES = {
    "en": ["english", "इंग्लिश", "इंग्लिश", "अंग्रेजी", "अंग्रेज़ी", "angrezi", "angreji", "ಇಂಗ್ಲಿಷ್", "ఇంగ్లీష్", "ఇంగ్లిష్"],
    "hi": ["hindi", "हिंदी", "हिन्दी", "ಹಿಂದಿ", "హిందీ"],
    "mr": ["marathi", "मराठी", "ಮರಾಠಿ", "మరాఠీ"],
    "kn": ["kannada", "कन्नड़", "कन्नड", "ಕನ್ನಡ", "కన్నడ"],
    "ta": ["tamil", "तमिल", "தமிழ", "తమిళ"],
    "bn": ["bengali", "bangla", "बंगाली", "बांग्ला", "বাংলা", "বাঙালি"],
    "te": ["telugu", "तेलुगु", "तेलगु", "ತೆಲುಗು", "తెలుగు"],
}
ASK = re.compile(r"talk|speak|baat|bol|बात|बोल|बोलो|बोलिए|converse|कन्वर्स|टॉक|स्पीक|में|mein|me\b|in\b|please|प्लीज|"
                 r"ಮಾತಾಡ|ಮಾತನಾಡ|ಲ್ಲಿ|మాట్లాడ|లో|मध्ये|बोला|करो|kar|chalo|चलो|let|பேசு|பேசலாம்|ில்|বলুন|বলো|কথা|য়", re.I)

# Common English words as a Hindi transcriber spells them. Two or more in a short turn: it was English.
TRANSLIT = {"हेलो", "हैलो", "हाय", "माय", "आई", "यू", "कैन", "टॉक", "प्लीज", "प्लीज़", "व्हाट", "द", "इज", "इस", "एंड",
            "नॉट", "डोंट", "डिड", "हैव", "हैज", "माई", "मी", "वी", "दे", "दिस", "दैट", "विद", "फ्रॉम", "सैलरी", "पेमेंट",
            "इंग्लिश", "स्पीक", "लेट्स", "लेट", "कन्वर्स", "वांट", "नीड", "हेल्प", "थैंक", "यस", "नो", "ओके", "मनी",
            "अकाउंट", "गॉट", "सेंड", "सेंट", "बैंक", "मैसेज", "कॉल", "डू", "हाउ", "वेयर", "वाय", "ऑफ", "टू", "फॉर",
            "ऑन", "इन", "एम", "आर", "वॉज", "यौर", "योर", "विल", "बिकॉज़", "ओनर", "कंपनी", "पे", "पेड", "मंथ", "मंथ्स"}
HINDI_CORE = {"है", "हैं", "मेरा", "मेरी", "मेरे", "नहीं", "का", "की", "के", "से", "को", "ने", "और", "पर", "में", "था", "थी",
              "हूँ", "हूं", "क्या", "कर", "दो", "दिया", "गया", "गए", "रहा", "रही", "आप", "मुझे", "मैंने", "मैं"}


def asked_language(text: str) -> Optional[str]:
    """The language the person asked to talk in, if this short turn is such a request."""
    s = (text or "").lower().strip()
    if not s or len(s.split()) > 9:
        return None
    for lang, names in NAMES.items():
        if any(n in s for n in names):
            # "Kannada" alone, or with "talk / mein / baat karo": a request. A long story mentioning it is not.
            if len(s.split()) <= 2 or ASK.search(s):
                return lang
    return None


def english_in_devanagari(text: str) -> bool:
    words = re.findall(r"[ऀ-ॿ]+", text or "")
    if len(words) < 2:
        return False
    eng = sum(1 for w in words if w in TRANSLIT)
    hin = sum(1 for w in words if w in HINDI_CORE)
    return eng >= 2 and eng > hin

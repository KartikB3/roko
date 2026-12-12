"""What a scammer says on a live call, read by code.

Each cue is a pattern from public advisories on phone scams (digital arrest, fake bank
calls, "safe RBI account", remote-access apps). A red cue makes Roko speak up; an amber one
only shows on the screen. The window is the last few sentences, because a scam ask often
spans two ("Your account is frozen." / "Move the money to this safe account.").
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..check.rules import asks_for_secret
from ..numbers import norm


@dataclass
class Cue:
    id: str
    red: bool
    detail: str


def _r(*alts: str) -> re.Pattern:
    return re.compile("|".join(alts))


SAFE_ACCOUNT = _r(r"safe account", r"secure account", r"rbi (account|ke account|के खाते)", r"verification account",
                  r"सुरक्षित खात", r"सेफ अकाउंट", r"surakshit khat", r"ಸುರಕ್ಷಿತ ಖಾತೆ", r"సురక్షిత ఖాతా")
MOVE_MONEY = _r(r"transfer", r"move (the |your )?money", r"paise (bhej|dal|transfer)", r"पैसे (भेज|डाल|ट्रांसफर)",
                r"ಹಣ (ಕಳುಹಿಸಿ|ಹಾಕಿ)", r"డబ్బు (పంపండి|వేయండి)")
DIGITAL_ARREST = _r(r"digital arrest", r"डिजिटल अरेस्ट", r"ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್", r"డిజిటల్ అరెస్ట్", r"arrest warrant",
                    r"गिरफ्तारी (का )?वारंट", r"you (are|will be) (under )?arrest", r"aapko arrest", r"आपको (गिरफ्तार|अरेस्ट)",
                    r"ನಿಮ್ಮನ್ನು ಬಂಧಿಸ", r"మిమ్మల్ని అరెస్ట్")
AGENCY = _r(r"\bcbi\b", r"सीबीआई", r"\bed\b", r"enforcement directorate", r"customs", r"कस्टम", r"narcotics", r"ncb",
            r"cyber cell", r"साइबर सेल", r"crime branch", r"police", r"पुलिस", r"ಪೊಲೀಸ್", r"పోలీస్", r"trai", r"ट्राई")
STAY = _r(r"(don't|do not) (disconnect|cut|hang up)", r"call (mat|na) kat", r"फ़ोन मत काट", r"फोन मत काट", r"kaatna mat",
          r"stay on (the )?(video|call|camera)", r"camera on", r"video (call )?pe (raho|rahiye|baithe)", r"वीडियो (कॉल )?पर रह",
          r"ಕಾಲ್ ಕಟ್ ಮಾಡಬೇಡಿ", r"కాల్ కట్ చేయకండి")
SECRET = _r(r"(don't|do not) tell (anyone|your family|anybody)", r"kisi ko (mat|na) bata", r"किसी को (मत|न) बता",
            r"ghar (walon|waalon) ko (mat|na)", r"घरवालों को (मत|न)", r"keep (this|it) (secret|confidential)",
            r"ಯಾರಿಗೂ ಹೇಳಬೇಡಿ", r"ఎవరికీ చెప్పకండి")
REMOTE = _r(r"anydesk", r"any desk", r"teamviewer", r"team viewer", r"quick ?support", r"rustdesk", r"airdroid",
            r"screen ?share", r"स्क्रीन शेयर", r"एनीडेस्क", r"ಎನಿಡೆಸ್ಕ್", r"ఎనీడెస్క్")
FINE = _r(r"(pay|deposit|bhar|jama)\w* .{0,25}(fine|penalty|jurmana|जुर्माना|settlement|bail)",
          r"(fine|penalty|jurmana|जुर्माना|bail|settlement).{0,25}(pay|bhar|jama|भर|जमा)")
GIFT = _r(r"gift card", r"google play (card|voucher|code)", r"amazon (pay )?voucher", r"गिफ्ट कार्ड")
DRUGS = _r(r"drugs", r"narcotic", r"ड्रग्स", r"नशीले", r"ಡ್ರಗ್ಸ್", r"డ్రగ్స్", r"passports", r"illegal (items|parcel)")
PARCEL = _r(r"parcel", r"package", r"courier", r"fedex", r"dhl", r"पार्सल", r"कूरियर", r"ಪಾರ್ಸೆಲ್", r"పార్సిల్")
UPI_PIN_RECEIVE = _r(r"(enter|daal|dal|डाल|ಹಾಕಿ|ఎంటర్)\w* .{0,30}pin.{0,40}(receive|milega|मिलेगा|paane|refund|cashback)",
                     r"(receive|milega|मिलेगा|refund|cashback).{0,40}(enter|daal|dal|डाल)\w* .{0,10}pin")
BLOCKED = _r(r"(account|card|sim|number|खाता|अकाउंट|सिम|ಖಾತೆ|ఖాతా).{0,25}(block|band|बंद|freeze|frozen|suspend|ಬ್ಲಾಕ್|బ్లాక్)")
KYC = _r(r"\bkyc\b", r"केवाईसी", r"ಕೆವೈಸಿ", r"కేవైసీ")
APP_LINK = _r(r"\.apk", r"download (this|the) app", r"install (this|the) app", r"ऐप (डाउनलोड|इंस्टॉल)", r"link (bhej|send)")


def cues(window: str, latest: str) -> list[Cue]:
    """Cues in the last few sentences. `latest` is the newest sentence alone (for asks that must be fresh)."""
    s, l = norm(window), norm(latest)
    out: list[Cue] = []
    if asks_for_secret(l):
        out.append(Cue("otp", True, "Asked for an OTP, PIN or password."))
    if DIGITAL_ARREST.search(s) or (AGENCY.search(s) and STAY.search(s)):
        out.append(Cue("digital_arrest", True, "Threatened arrest over the phone or kept the person on a video call."))
    if SAFE_ACCOUNT.search(s) and MOVE_MONEY.search(s) or SAFE_ACCOUNT.search(l):
        out.append(Cue("safe_account", True, "Asked to move money to a 'safe' or 'RBI' account."))
    if REMOTE.search(s):
        out.append(Cue("remote_app", True, "Asked to install a screen-sharing or remote-control app."))
    if SECRET.search(s):
        out.append(Cue("secrecy", True, "Told the person to keep the call secret from family."))
    if FINE.search(s) and AGENCY.search(s):
        out.append(Cue("fine", True, "Demanded a fine or settlement over the phone."))
    if GIFT.search(s):
        out.append(Cue("gift_card", True, "Asked for payment in gift cards or vouchers."))
    if DRUGS.search(s) and PARCEL.search(s):
        out.append(Cue("courier_drugs", True, "Claimed a parcel in the person's name holds drugs."))
    if UPI_PIN_RECEIVE.search(s):
        out.append(Cue("upi_pin_receive", True, "Said to enter a UPI PIN to receive money."))
    if BLOCKED.search(s):
        out.append(Cue("blocked", False, "Says an account, card or SIM will be blocked."))
    if KYC.search(s):
        out.append(Cue("kyc", False, "Talks about KYC."))
    if APP_LINK.search(s):
        out.append(Cue("app_link", False, "Wants the person to open a link or install an app."))
    if STAY.search(s) and not any(c.id == "digital_arrest" for c in out):
        out.append(Cue("stay", False, "Wants the person to stay on the line."))
    return out

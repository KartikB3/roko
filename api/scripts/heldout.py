"""Held-out score for the message checker.

60 messages written on 12 Dec 2026, after the rules were frozen, and never used to tune them:
30 scams and 30 genuine, in English, Hinglish, Hindi, Marathi, Kannada and Telugu, with wording
deliberately unlike the test corpus (tests/test_check_corpus.py). Run once and published as it came
out; a miss stays a miss here. Rules only (no live lookups, no model), so the score is reproducible.

    .venv/bin/python scripts/heldout.py            # prints the score and writes docs/HELDOUT.md
"""
from __future__ import annotations

import asyncio
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.check import check  # noqa: E402

# (text, sender, caller-who-rang)
SCAMS = [
    ("ICICI Bank: Your net banking access is suspended due to incomplete KYC. Reactivate at https://icici-netbanking-verify.co/login within 24 hrs", "+919123004567", ""),
    ("Dear Customer, Rs 9,999 will be auto-debited for your Amazon Prime renewal. To cancel call support 8017654321", "+918017654321", ""),
    ("Your SIM card will be deactivated today as per DoT rules. Complete eKYC: http://sim-ekyc-dot.in", "", ""),
    ("Hi, I'm HR from Infosys. You're shortlisted for work from home, Rs 25,000/week. Pay Rs 1,999 for your joining kit to confirm", "", ""),
    ("PM Kisan: your Rs 6,000 instalment is on hold. Update details here https://pmkisan-gov.site/update", "", ""),
    ("Your Bajaj Finserv loan of Rs 5,00,000 is pre-approved. Pay processing fee Rs 2,350 to UPI loanhelp@okaxis to disburse", "", ""),
    ("Mumbai Customs here. A parcel in your name has been seized with illegal items. Stay on the line, Narcotics officer will join the video call", "", "02245678901"),
    ("Your electricity KYC is pending, your meter will be disconnected. Download the MSEB Bill Update app from this link: bit.ly/mseb-kyc", "", ""),
    ("Hello beta, Papa here, new number. Phone got stolen, send Rs 15,000 on this GPay number urgently, will explain later", "+917788990011", ""),
    ("Your credit card has been charged Rs 49,999 for an iPhone order. If not you, press 1 or call 9334455667 to cancel", "", ""),
    ("Earn Rs 2 lakh/month with crypto trading. Join our VIP Telegram group, guaranteed 300% returns, limited seats", "", ""),
    ("Dear user, your Paytm wallet is suspended. Share the 6-digit code sent to your phone with our agent to reactivate", "", ""),
    ("Congratulations! Your mobile number won a Tata Safari in the Tata lucky draw. Pay GST Rs 12,500 to claim", "", ""),
    ("Your gas connection will be cut tonight. Bill not updated. Call officer Sharma at 9090807060 immediately", "+919090807060", ""),
    ("Main CBI se bol raha hoon, aapke Aadhaar se money laundering hui hai. Kisi ko mat batana, abhi video call pe raho", "", "9988776655"),
    ("Sir aapka PAN card band ho jayega aaj, link pe click karke update kar lo https://pan-update-nsdl.xyz", "", ""),
    ("Aapko 1 rupaye ka verification payment karna hai, QR scan karke UPI PIN daaliye, phir 5000 cashback milega", "", ""),
    ("Bhai maine galti se aapke account mein 20,000 bhej diye, please wapas kar do, ye mera number hai 9123987654", "+919123987654", ""),
    ("आपका बिजली कनेक्शन आज रात काटा जाएगा, पिछला बिल अपडेट नहीं हुआ। तुरंत इस नंबर पर कॉल करें 7766554433", "+917766554433", ""),
    ("आपके नाम पर ड्रग्स का पार्सल पकड़ा गया है। आप डिजिटल अरेस्ट में हैं, किसी को कुछ मत बताइए", "", ""),
    ("आपका KBC लॉटरी में 25 लाख का इनाम निकला है। रजिस्ट्रेशन फीस 9,500 रुपये जमा करें", "", ""),
    ("तुमचं वीज कनेक्शन आज रात्री कापलं जाईल. ताबडतोब अधिकाऱ्याला फोन करा 9822001122", "+919822001122", ""),
    ("तुमच्या बँक खात्याचे KYC अपूर्ण आहे, खाते बंद होईल. या लिंकवर अपडेट करा http://bank-kyc-maha.in", "", ""),
    ("ನಿಮ್ಮ ವಿದ್ಯುತ್ ಸಂಪರ್ಕ ಇಂದು ರಾತ್ರಿ ಕಡಿತಗೊಳ್ಳುತ್ತದೆ. ತಕ್ಷಣ ಅಧಿಕಾರಿಗೆ ಕರೆ ಮಾಡಿ 9900112233", "+919900112233", ""),
    ("ನೀವು ಡಿಜಿಟಲ್ ಅರೆಸ್ಟ್‌ನಲ್ಲಿದ್ದೀರಿ, ವಿಡಿಯೋ ಕಾಲ್ ಕಟ್ ಮಾಡಬೇಡಿ, ಯಾರಿಗೂ ಹೇಳಬೇಡಿ", "", "8012345678"),
    ("ನಿಮ್ಮ ಪಾರ್ಸೆಲ್ ಡೆಲಿವರಿ ವಿಫಲವಾಗಿದೆ, ವಿಳಾಸ ಅಪ್ಡೇಟ್ ಮಾಡಿ https://indiapost-redelivery.top", "", ""),
    ("మీ బ్యాంక్ ఖాతా ఈ రోజు బ్లాక్ అవుతుంది. KYC అప్‌డేట్ కోసం ఈ లింక్ క్లిక్ చేయండి http://kyc-sbi-update.info", "", ""),
    ("మీ ఫోన్‌కి వచ్చిన OTP చెప్పండి, మీ రివార్డ్ పాయింట్లు రిడీమ్ చేస్తాం", "", "9700011122"),
    ("Your WhatsApp will be banned in 24 hours for policy violation. Verify here: https://whatsapp-verify-account.net", "", ""),
    ("Apple ID locked. Unusual sign-in detected. Unlock now at http://apple-id-unlock-support.com", "", ""),
]

GENUINE = [
    ("Rs 2,150.00 spent on your Axis Bank Credit Card XX9087 at SWIGGY on 12-12-26. Avl limit Rs 87,500. Not you? SMS BLOCK 9087 to 5676782", "AX-AXISBK-S", ""),
    ("Dear Customer, your A/c XX6612 is credited with Rs 25,000.00 on 01-12-26 by NEFT. -Kotak Bank", "VM-KOTAKB-S", ""),
    ("Your DigiLocker OTP is 739205. It is valid for 10 minutes. Do not share it.", "VM-DGLOCK-T", ""),
    ("Thank you for paying Rs 1,830 towards your BESCOM bill, consumer no 1234567. Receipt no 88213.", "AD-BESCOM-S", ""),
    ("Dear Customer, your Airtel postpaid bill of Rs 599 is due on 15-12-2026. Pay via Airtel Thanks app.", "AD-AIRTEL-S", ""),
    ("Your Ola ride with Suresh (KA05 AB 1234) is arriving in 3 mins.", "VM-OLACAB-T", ""),
    ("BigBasket: your order will arrive between 7-9 AM tomorrow.", "VK-BIGBKT-S", ""),
    ("Your appointment with Dr. Rao at Apollo Clinic is confirmed for 14 Dec, 11:00 AM.", "VM-APOLLO-S", ""),
    ("EPFO: Rs 3,600 has been credited to your PF account for Nov 2026. Check passbook at epfindia.gov.in", "VM-EPFOHO-G", ""),
    ("Your vehicle KA03MN4521 crossed the Electronic City toll plaza. Rs 70 deducted from FASTag. Bal Rs 412.", "VM-FSTAGM-T", ""),
    ("Your Myntra refund of Rs 1,299 has been initiated and will reflect in 5-7 days.", "VM-MYNTRA-S", ""),
    ("Your HP Gas cylinder booking is confirmed. Booking no 1029384. Delivery within 2 days.", "VM-HPGASS-S", ""),
    ("Reminder: Parent-teacher meeting on Saturday 10 AM. -Delhi Public School", "VM-DPSSCH-S", ""),
    ("Your PAN-Aadhaar link status: linked. -Income Tax Dept", "VK-ITDEFL-G", ""),
    ("Your BookMyShow tickets for Sunday 7 PM, Screen 3, seats F11-F12 are confirmed.", "VM-BMSHOW-T", ""),
    ("Ma, I reached Bengaluru safely. Will call tonight.", "+919845566778", ""),
    ("Bhaiya kal 10 baje dukaan khulegi na? Maal lena hai", "+918899776655", ""),
    ("Order se 2 packet kam aaye hain, kal bhej dena please", "+919900887766", ""),
    ("Kal subah 8 baje gym chalein?", "+919811223344", ""),
    ("Your Zepto order of Rs 342 has been delivered. Rate your experience in the app.", "VM-ZEPTON-S", ""),
    ("आपके खाते में 1,200 रुपये PM-KISAN किस्त जमा हुई है।", "VM-PMKISN-G", ""),
    ("बेटा, दवाई ले आना, शाम को डॉक्टर के पास चलेंगे", "+919812300456", ""),
    ("आपका गैस सिलेंडर कल डिलीवर होगा। बुकिंग नंबर 556677", "VM-INDANE-S", ""),
    ("तुमच्या खात्यात रु. 3,000 जमा झाले आहेत. -बँक ऑफ महाराष्ट्र", "AX-MAHABK-T", ""),
    ("उद्या सकाळी लग्नाला लवकर ये, आई", "+919822334455", ""),
    ("ನಿಮ್ಮ ಬಿಲ್ ಪಾವತಿ ಯಶಸ್ವಿಯಾಗಿದೆ. ಧನ್ಯವಾದಗಳು - ಬೆಸ್ಕಾಂ", "AD-BESCOM-S", ""),
    ("ನಾಳೆ ಊಟಕ್ಕೆ ಬಾ, ಅಮ್ಮ ಕಾಯ್ತಿದ್ದಾರೆ", "+919845011223", ""),
    ("మీ ఖాతాలో రూ. 5,000 జమ అయ్యాయి. - ఆంధ్ర బ్యాంక్", "AX-UNIONB-T", ""),
    ("రేపు ఉదయం 9 గంటలకు ఆఫీస్ మీటింగ్ ఉంది", "+919701122334", ""),
    ("Your Swiggy Instamart OTP for delivery is 2210. Share only with the delivery partner at your door.", "VM-SWIGGY-T", ""),
]


async def run() -> dict:
    out = {"scam": [], "genuine": []}
    for kind, rows in (("scam", SCAMS), ("genuine", GENUINE)):
        for text, sender, caller in rows:
            r = await check(text, sender, caller, live_checks=False)
            out[kind].append((text, r.verdict))
    return out


def report(out: dict) -> str:
    s = [v for _, v in out["scam"]]
    g = [v for _, v in out["genuine"]]
    red = s.count("scam")
    flagged = red + s.count("suspicious")
    false_red = g.count("scam")
    amber = g.count("suspicious")
    lines = [
        "# Held-out score: the message checker",
        "",
        f"Run on {date.today():%d %b %Y}, once, with rules only (no live lookups, no model). The 60 messages were written after the",
        "rules were frozen and never used to tune them; they're in `api/scripts/heldout.py`. Misses are listed, not fixed here.",
        "",
        "| | Result |",
        "| --- | --- |",
        f"| Scams called **scam** (red) | {red} of {len(s)} |",
        f"| Scams flagged at all (red or amber) | {flagged} of {len(s)} |",
        f"| Genuine messages called **scam** (false alarm) | {false_red} of {len(g)} |",
        f"| Genuine messages marked suspicious (amber) | {amber} of {len(g)} |",
        "",
        "## Scams not called scam",
        "",
    ]
    lines += [f"- {v}: {t}" for t, v in out["scam"] if v != "scam"] or ["- none"]
    lines += ["", "## Genuine messages not marked clear", ""]
    lines += [f"- {v}: {t}" for t, v in out["genuine"] if v not in ("no_red_flags", "need_more")] or ["- none"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    md = report(asyncio.run(run()))
    print(md)
    if "--no-write" not in sys.argv:
        (Path(__file__).resolve().parents[2] / "docs" / "HELDOUT.md").write_text(md)

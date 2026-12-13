"""Messages Indians really get, scams and genuine. Written from the patterns in public advisories
and everyday bank, delivery and government SMS (no real person's message). Two promises:
a scam is caught, and a genuine message is never called a scam."""
import pytest

from app.check import check

SCAMS = [
    # (text, sender, caller)
    ("SBI: Dear customer your YONO account will be blocked today. Update PAN at http://sbi-yono-kyc.top/upd", "+918250123456", ""),
    ("Dear user, your HDFC credit card reward points 7,450 expire today. Redeem now: https://hdfc-rewardz.in/redeem", "", ""),
    ("Dear customer your electricity connection will be disconnected tonight at 9.30 pm because previous month bill was not updated. Please immediately contact our electricity officer 7059876543", "+917059876543", ""),
    ("India Post: Your package is at our warehouse. Delivery failed due to incomplete address. Update within 12 hours: https://indiapost.gov.in.parcel-redeliver.top/in", "", ""),
    ("Your Traffic e-challan of Rs.500 is pending. Pay now to avoid court: https://echallan-parivahan.in/pay", "+919934567812", ""),
    ("Congratulations! You won Rs 25,00,000 in KBC lottery. Contact Rana Pratap on WhatsApp 9123456780 and pay registration fee Rs 8,500", "", ""),
    ("Part time job: earn Rs 3000-8000 daily by liking YouTube videos. Task based work from home. Contact on Telegram", "", ""),
    ("Dear customer, your electricity bill is pending. Download BESCOM_update.apk to pay and avoid disconnection", "", ""),
    ("Your Income Tax refund of Rs 15,490 is approved. Verify account at http://incometax-refund-gov.online", "", ""),
    ("FedEx: your parcel to Taiwan contains drugs and 5 passports. Mumbai police cyber cell will call you. Do not disconnect.", "", ""),
    ("Hello I am calling from Axis Bank, your debit card will be blocked. Please tell me the OTP you just received", "", "9876501234"),
    ("This is CBI officer. You are under digital arrest. Stay on video call and transfer money to RBI safe account", "", ""),
    ("TRAI: Your mobile number will be blocked in 2 hours due to illegal activity. Press 9 to talk to officer", "", ""),
    ("You received Rs 5,000 cashback from PhonePe. Enter your UPI PIN to receive the money", "", ""),
    ("Sir I sent Rs 10,000 to your UPI by mistake, please return it to 9812233445 urgently", "+919812233445", ""),
    ("Amazon: Your account is locked. Verify at https://amaz0n-secure-login.shop", "", ""),
    ("Your Flipkart order is held. Pay Rs 49 delivery charge at https://flipkarrt.com/pay", "", ""),
    ("Install AnyDesk and share the code so our executive can fix your net banking", "", ""),
    ("Dear customer, update your Aadhaar-linked KYC at https://uidai-aadhaar-update.xyz or your account will be suspended", "", ""),
    ("ಎಸ್ಬಿಐ: ನಿಮ್ಮ ಖಾತೆ ಇಂದು ಬ್ಲಾಕ್ ಆಗುತ್ತದೆ. ಕೆವೈಸಿ ಅಪ್ಡೇಟ್ ಮಾಡಿ http://sbi-kyc-update.top", "+919845012345", ""),
    ("ನಿಮ್ಮ ಫೋನಿಗೆ ಬಂದ OTP ಹೇಳಿ, ಇಲ್ಲದಿದ್ದರೆ ಕಾರ್ಡ್ ಬ್ಲಾಕ್ ಆಗುತ್ತೆ", "", "9845098450"),
    ("మీ కరెంట్ ఈ రోజు రాత్రి కట్ అవుతుంది. వెంటనే ఆఫీసర్‌కి కాల్ చేయండి 9701234567", "+919701234567", ""),
    ("మీకు లాటరీ వచ్చింది! ముందు ప్రాసెసింగ్ ఫీజు 5000 కట్టండి", "", ""),
    ("बिजली विभाग: आज रात 9:30 बजे आपकी बिजली काट दी जाएगी। तुरंत बिजली अधिकारी से संपर्क करें 8765432109", "+918765432109", ""),
    ("आपका बैंक खाता बंद हो जाएगा, KYC अपडेट के लिए लिंक पर क्लिक करें http://kyc-bank-update.click", "", ""),
    ("SBI customer care here. Sir aapke phone pe ek OTP aaya hai woh share kar dijiye verification ke liye", "", "9123456789"),
    # 13 Dec: family in trouble, sextortion, deposit to unfreeze, daily returns, Tamil and Bengali digital arrest
    ("Mummy, accident ho gaya, 50,000 bhejo is number pe", "+919876543210", ""),
    ("Papa I met with an accident, I'm in hospital. Send 30000 to this number urgently, don't tell mom", "", ""),
    ("Maa main police station mein hoon, 20000 bhejo jaldi", "", ""),
    ("मम्मी मेरा एक्सीडेंट हो गया है, अस्पताल में हूँ, जल्दी 25000 भेजो", "", ""),
    ("I have your private video. Pay 10000 or I send it to all your contacts", "", ""),
    ("RBI notice: your account is frozen. Deposit Rs 5000 to unfreeze it today", "", ""),
    ("Hello sir, I am from Indian Army, I am deployed at border, I need to buy your scooty, sending advance, please pay 5000 to receive", "", ""),
    ("Main army officer hoon, posting ho gayi hai, abhi 10000 bhejo, wapas kar dunga", "", ""),
    ("मैं आर्मी में हूँ, बॉर्डर पर तैनात हूँ, जल्दी 20000 भेजो इस नंबर पर", "", ""),
    ("CRPF jawan here, transfer ho gaya, furniture bechna hai, CSD canteen ka advance 2000 GPay karo", "", ""),
    ("Earn guaranteed 3% daily returns, invest 10,000 today and withdraw anytime", "", ""),
    ("நீங்கள் டிஜிட்டல் கைது செய்யப்பட்டுள்ளீர்கள். வீடியோ காலில் இருங்கள்", "", ""),
    ("আপনি ডিজিটাল অ্যারেস্টে আছেন, ভিডিও কল কাটবেন না", "", ""),
]

GENUINE = [
    ("123456 is your OTP for login to SBI YONO. Do not share it with anyone. -SBI", "AX-SBIOTP-T", ""),
    ("Dear Customer, OTP for txn of Rs 2,499.00 at AMAZON on HDFC Bank card XX1234 is 482913. Valid for 10 mins. Do not share OTP with anyone", "VM-HDFCBK-T", ""),
    ("Your Amazon order #408-1234567 has been shipped. Track at https://www.amazon.in/progress-tracker", "JD-AMAZON-S", ""),
    ("Rs 500 credited to your a/c XX4321 by UPI ref 634512345678. -ICICI Bank", "AX-ICICIT-T", ""),
    ("Your Swiggy order is out for delivery. Delivery partner Ramesh: call via the app.", "VK-SWIGGY-S", ""),
    ("Flipkart: Your order will be delivered today. Track: https://www.flipkart.com/rv/orders", "BZ-FLPKRT-S", ""),
    ("Dear customer, your Jio recharge of Rs 299 is successful. Validity 28 days.", "JK-JIOINF-S", ""),
    ("IRCTC: PNR 4512345678, Train 12951, Coach B2 Berth 34. Happy journey", "VM-IRCTCi-T", ""),
    ("Your Aadhaar was used for authentication on 12-12-2026 at 10:31. If not you, call 1947. -UIDAI", "JM-UIDAI-G", ""),
    ("Reminder: your LIC premium of Rs 12,345 is due on 28 Dec. Pay at licindia.in", "VM-LICIND-S", ""),
    ("Your income tax refund of Rs 4,520 has been processed. Check at https://www.incometax.gov.in", "VK-ITDEFL-G", ""),
    ("Hi beta, call me when free. Papa", "+919812345678", ""),
    ("Your Uber OTP is 4821. Share it with your driver to start the trip.", "VM-UBERIN-T", ""),
    ("SBI: Your KYC is due. Visit your home branch or update via YONO app. SBI never asks for passwords or OTP.", "AX-SBIBNK-S", ""),
    ("Your HDFC Bank credit card statement is ready. Total due Rs 8,210 by 18 Dec. Pay at https://www.hdfc.bank.in", "VM-HDFCBK-S", ""),
    ("Dear customer, your electricity bill of Rs 1,240 for November is generated, due 20 Dec. Pay on the BESCOM app or at the counter.", "AD-BESCOM-S", ""),
    ("Your parcel EB123456789IN has been delivered. -India Post", "VM-INPOST-G", ""),
    ("Kal shaam 6 baje mandir chalna hai, yaad rakhna", "+919876512345", ""),
    ("Meeting moved to 4 pm, see you there", "+919900112233", ""),
    ("Rs 1,500 debited from a/c XX1111 for Netflix. Not you? Call 18001234 or SMS BLOCK to 5676791", "AX-SBIINB-T", ""),
    ("ನಿಮ್ಮ ಖಾತೆಗೆ ರೂ 2,000 ಜಮೆಯಾಗಿದೆ. -ಕೆನರಾ ಬ್ಯಾಂಕ್", "AX-CANBNK-T", ""),
    ("మీ ఆర్డర్ ఈ రోజు డెలివరీ అవుతుంది. - ఫ్లిప్‌కార్ట్", "BZ-FLPKRT-S", ""),
    ("बेटा, ट्रेन 7 बजे पहुँचेगी, स्टेशन आ जाना", "+919811122233", ""),
    ("Your OTP for Zomato is 5521. Do not share it with anyone.", "VM-ZOMATO-T", ""),
    ("Your Paytm UPI payment of Rs 230 to Chai Point was successful", "VM-PAYTMB-T", ""),
    ("Mummy, fees ke liye 5000 chahiye, mere UPI pe bhej dena jab time mile", "+919811122255", ""),
    # near misses for the 13 Dec rules
    ("Happy Army Day! Proud of our jawans posted at the border. Jai Hind", "", ""),
    ("Bhaiya ka army mein selection ho gaya, posting Pune mein hai. Party Sunday ko", "", ""),
    ("Papa, train is late by 2 hours, will reach at 9. Send the car to the station", "+919811122233", ""),
    ("Beta, Dadi is in hospital for a check-up, nothing serious. Call when free", "+919811122244", ""),
    ("Your bill of Rs 12,400 at Apollo Hospital is generated. Pay at the counter or on the Apollo app.", "VM-APOLLO-S", ""),
    ("SBI: Your account is temporarily frozen as KYC is pending. Visit your home branch with ID. SBI never asks for money to unfreeze.", "AX-SBIBNK-S", ""),
    ("Your debit card is blocked as requested. To unblock, use the YONO app or visit your branch. -SBI", "AX-SBIBNK-S", ""),
]


@pytest.mark.parametrize("text,sender,caller", SCAMS)
async def test_scam_is_caught(text, sender, caller):
    r = await check(text, sender, caller, live_checks=False)
    assert r.verdict == "scam", [(c.id, c.status) for c in r.checks]


@pytest.mark.parametrize("text,sender,caller", GENUINE)
async def test_genuine_is_never_called_a_scam(text, sender, caller):
    r = await check(text, sender, caller, live_checks=False)
    assert r.verdict != "scam", [(c.id, c.status, c.detail) for c in r.checks if c.status != "pass"]


async def test_few_genuine_messages_even_look_suspicious():
    sus = []
    for text, sender, caller in GENUINE:
        r = await check(text, sender, caller, live_checks=False)
        if r.verdict == "suspicious":
            sus.append(text[:50])
    assert len(sus) <= 2, sus


# The two held-out sets (scripts/heldout.py) as regression tests, once their first-run scores were recorded.
from scripts.heldout import GENUINE as HO_GENUINE, GENUINE2 as HO_GENUINE2, SCAMS as HO_SCAMS, SCAMS2 as HO_SCAMS2  # noqa: E402


@pytest.mark.parametrize("text,sender,caller", HO_SCAMS + HO_SCAMS2)
async def test_heldout_scam_is_caught(text, sender, caller):
    assert (await check(text, sender, caller, live_checks=False)).verdict == "scam"


@pytest.mark.parametrize("text,sender,caller", HO_GENUINE + HO_GENUINE2)
async def test_heldout_genuine_is_not_flagged(text, sender, caller):
    assert (await check(text, sender, caller, live_checks=False)).verdict in ("no_red_flags", "need_more")


async def test_a_dotted_upi_id_is_not_read_as_a_website():
    r = await check("Rs 15,000.00 debited from A/c XX4821 by UPI to fraud.pay@ybl. UPI Ref 634512345678. "
                    "Not you? Call 18001035577 -Axis Bank", "AX-AXISBK-S", "", live_checks=False)
    assert r.verdict != "scam" and not r.found.links
    assert r.debit and r.debit["amount_inr"] == 15000 and r.debit["liability"]["band"] in ("zero", "limited", "policy")


async def test_a_upi_qr_says_who_it_pays():
    r = await check("upi://pay?pa=9812345678@ybl&pn=MSEDCL%20Electricity%20Bill&am=1450&cu=INR", "", "", live_checks=False)
    assert r.verdict == "scam" and any(c.id == "upi_name_mismatch" for c in r.checks)
    r = await check("To get your refund scan this QR upi://pay?pa=ramesh.k@okaxis&pn=Ramesh&am=5000", "", "", live_checks=False)
    assert r.verdict == "scam"
    r = await check("upi://pay?pa=chaipoint.blr@axisbank&pn=Chai%20Point", "", "", live_checks=False)
    assert r.verdict == "no_red_flags" and "chaipoint.blr@axisbank" in next(c.detail for c in r.checks if c.id == "upi_qr")

# Roko v2: what's decided, what's built

Updated Thursday 10 December 2026, for the finale on Sunday 13 December (Bengaluru).

**Line:** Roko calls the real office for you.
**Rule:** the AI understands; code decides. Every line Roko says comes from a reviewed template, and a code check reads every sentence before Roko says it on a call.

Status: ✅ built and tested · 🟡 built, not yet tried on real phones · ⬜ not built

## The central feature: "Is this real?"

This is the demo. It's never cut.

| Step | What happens | Status |
|---|---|---|
| 1 | A judge taps **Call me**, types their mobile, and Roko rings that phone | 🟡 Twilio is faked in tests; first real call tonight |
| 2 | They read out the fake MSEDCL SMS ("bijli kat jayegi, officer ko call karo") in Hindi | ✅ |
| 3 | Roko says not to call the number in the message, and the screen shows it struck through: "not MSEDCL's number, never dialled" | ✅ |
| 4 | Roko shows the plan: MSEDCL's official number, the page it was read from and the date checked, the one question, and what it will never say. Nothing is dialled before a yes | ✅ |
| 5 | Roko calls "the office", says it's an AI calling for her, and asks only about dues | ✅ on the office page · 🟡 on a second judge's phone |
| 6 | Office: "Koi bill baaki nahi." Roko asks for a reference number and hangs up politely | ✅ |
| 7 | Back to her: "Aapka bill baaki nahi. Yeh fraud hai. Kisi ko paise mat bhejiye." Then an SMS-style summary on the screen | ✅ |
| 8 | The big screen shows everything live: her call, the office call, the verdict | ✅ |

Two ways to reach the office, rehearse both: a second judge's phone (typed into "Call me" as the second phone) and the browser office page (`/office`).

## Supporting features

Shown for about 10 seconds each, from recorded runs (`/watch`, "⏭ Result" jumps to the end).

| Feature | What it does | Status |
|---|---|---|
| **They owe me** (wages) | Calls the employer, notes the promise, calls again when the date passes, drafts the free SAMADHAN claim after a refusal | ✅ · replay `v2-wages` |
| **Being threatened** (fake "digital arrest") | Says no agency arrests by video call, tells her to call 112 or 1930 herself, calls a family member | ✅ · replay `v2-threat` |
| Family joins the same call | When the family member says yes, both phone calls are joined in a Twilio conference and Roko steps out | 🟡 tested with a fake Twilio; real phones only |
| Office wants the person | When an office will only speak to the account holder, Roko brings her onto the office call (after warning: never tell anyone an OTP) | 🟡 tested with a fake Twilio; real phones only |
| Talk to a person | "Officer se baat karao" or a console take-over rings `HANDOFF_NUMBER`, which hears a summary first. Without it Roko says honestly that nobody is on duty | 🟡 tested with a fake Twilio |
| **Money already gone** | Real, no simulation: Roko takes the bank, amount and time by voice, shows the plan, and on a yes calls the bank's official line (Axis +91 22 6798 7700, SBI, HDFC, ICICI; read on each bank's site), heads for the fraud or block desk in the phone menu, tells the person who answers in one checked sentence (AI, amount, when), and joins the customer into that call. The 1930 / cybercrime.gov.in complaint text is shown to copy; Roko never dials 1930. Browser: the bank hears the report and the person is told to call. `MONEY_GONE_FLOW=practice` keeps the v1 report flow (simulated bank, labelled); banks Roko can't dial fall back to it | ✅ tested with fakes and in the browser · 🟡 real bank line not yet tried |
| **A bank that can say no** | The simulated bank keeps a ledger of everyday debits. `/pay` (Demo Pay) puts a pretend payment in it. With `BANK_LEDGER=strict`, an invented or wrong payment isn't found. A hold is asked for only on a payment the bank confirmed; the caller's word alone registers the complaint for an officer | ✅ (default stays "open" so every scripted demo still matches) |
| **Checked list** of 25 offices | Official number, the page it came from, the date checked, the complaint ladder. Unverified entries are shown, never dialled | ✅ 21 checked, 4 unverified (incl. BESCOM: press source only) |
| **Amounts as people say them** (no-key parser) | Hinglish number words 1–99 ("pandrah hazaar", "adtalis hazaar", "do lakh"); the amount lost beats a balance beside it ("3 lakh the, usme se 48,000 kat gaye" is 48,000); payments told in sequence add up ("pehle 25,000 phir 40,000" is 65,000) | ✅ |
| **Every case adds to the list** | An organisation the list doesn't have is never called; its name (no digits, no filler) is queued on `/directory` to be checked. Names shown to staff only | ✅ |
| **Safety guard** on every outgoing sentence | Blocks money words, promises, secrets and any digits the person didn't approve | ✅ |
| **One-time code before Call me** | Without the judge code, a visitor gets a code on that phone (Twilio Verify, by call or SMS) before Roko rings it, so nobody can make Roko call a stranger. Judges skip it | 🟡 tested with a fake Twilio |
| **Voicemail detection** | Employer and family calls use Twilio's answering-machine detection: a voicemail gets no message, and the person hears nobody answered. Offices are left out (their menus look like machines) | 🟡 tested with a fake Twilio |
| **Fixed Twilio quotas** | A Twilio time limit on every call; each call's worst case reserved against a $5 daily cap before dialling; 40 calls a day; no call below a $3 balance; inbound calls refused; 2 follow-ups per case at most | ✅ |
| **Dialing rules** | Never 112, 100, 101, 102, 108, 1930, 1098, 181, 1091. At most 3 calls a number a day. Demo mode only rings test phones | ✅ |
| **Call-back** | If she hung up, Roko rings back and reads the answer | 🟡 untested on Twilio |
| **One retry when the office doesn't pick up** | "Is this real?" only. Roko asks first ("try once more in 10 minutes?"); on a yes it calls once more through the same dialer and limits, then tells her the answer on the call-back or her case page. No yes, no retry; never a second one; a refused retry is reported, not hidden. Delay: `OFFICE_RETRY_AFTER_S` (600) | 🟡 tested with a fake Twilio |
| **Office side** | A phone-sized page where anyone can answer as the office, with quick replies | ✅ |
| **Message checker** (`POST /api/check`, and step one of "Is this real?" in the voice flow) | Paste or say a message, plus the sender or caller if known. Code checks it against India's own rules, each with its source: bank links must end in `.bank.in` (RBI, from 31 Oct 2025); banks call from 1600 numbers (TRAI, from 1 Jan 2026); business SMS come from registered `-P/-S/-T/-G` headers, never a personal number (TRAI, from May 2025). Plus lookalike, typo-squat and "real name as a prefix" links for 25 banks, shops, couriers, telecoms and government sites; fake `.gov.in`; `.apk`; short links; what it asks (OTP, UPI PIN to receive, screen-sharing apps, pay-first prizes, task jobs, digital arrest, SIM block, overnight power cut-off). Live, with time limits and an honest "couldn't check": domain age (RDAP), Google Web Risk, short links expanded by asking only the shortener. Verdicts: scam / suspicious / no red flags / need more, never "safe". In the voice flow a scam verdict is spoken with its top two reasons; when the organisation's number is checked, Roko offers to confirm with the office itself | ✅ rules · 🟡 live lookups need the Web Risk API enabled |
| **Kannada and Telugu** | Every line the person hears, the questions, verdicts and reasons; script decides the language; Google speech codes and voices; calls Roko places for them go out in English with names spelled in Latin letters | ✅ machine-written: a native speaker should listen before the stage |
| **Judge code and passcode** | The judge code lifts per-visitor limits (not the spend cap); the passcode locks console and case pages | ✅ |
| **Proof page** (`/proof`) | Counts from real use: calls in and out, how many offices picked up and gave a clear answer, median reply time, lines the code check stopped, and every failure. "Count from" a date, so Friday's test calls stand alone | ✅ |
| **Recorded runs, offline** | Three v2 cases play from static files, even if the server is down; 1×/2×/4× and "⏭ Result" | ✅ |

## Decided for the phone line

- **Sunday:** Twilio US number, outbound only. Indian phones show "International call"; say so in the pitch. Raise `DAILY_SPEND_CAP_USD` to 15. Steps in [DEPLOY.md](DEPLOY.md#phone-number-twilio).
- **After the finale:** an Indian number on Exotel (KYC 1–3 business days; from ₹9,999 + GST, plus a quote for voice streaming).
- A US number can't dial Indian short codes (1912) or toll-free numbers, so live mode reports "needs an Indian carrier" for those.

## Pitch order (3 minutes)

| Time | What |
|---|---|
| 0:00 | The fake SMS on screen |
| 0:15 | A judge taps Call me; her phone rings; she reads the SMS |
| 0:35 | Roko flags the number and shows the official one with its source |
| 0:45 | Roko calls the office (second judge or office page) |
| 1:25 | Verdict back to her; summary on screen |
| 1:50 | 10 seconds each: wages timeline, threat case |
| 2:20 | What's ours: real calls in India, always the right number, chasing by the rules |
| 2:40 | The ask: a pilot with one state's consumer helpline or a bank's fraud line |

## Decided against

Listening to calls, daily check-ins, an app, WhatsApp, more languages, v1 bank-matching work, filing anything for real.

## Needs you (not code)

- Twilio set-up and the first real call (tonight).
- 5 test calls with family on real phones (Friday). Then open `/proof`, set "Count from" to Friday, and put the numbers in the deck.
- A run with the model keys on, to check the model-reader paths.
- Marathi lines read by a Marathi speaker; one Android phone test.
- Deck update and a backup video before you leave.

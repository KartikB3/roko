# Roko, explained from top to bottom

Written 13 December 2026, the morning of the finale. This is the one document to read if you want to understand the whole project: what it does, how every part works, what is real, what it costs, and where it can break.

---

## 1. The idea in one breath

Every scam-awareness app ends the same way: *"If in doubt, call your bank."* Most people never do. They don't know the right number, the menu is in English, they're scared, or the money is already gone and they don't know what to say.

**Roko makes that call for them.** You tell Roko what happened, in Hindi, Marathi, Kannada, Telugu, English or a mix. Roko finds the office's **official** number from a checked list (never a number from the scam message), tells you exactly what it will say, and only after you say *yes* does it phone the bank, the electricity board or the employer. Then it tells you what the office said and what to do next.

Three things make it different from a chatbot:

1. **It acts.** It places a real phone call to a real office.
2. **The AI understands; code decides.** A model only helps work out what you mean. Every sentence Roko speaks comes from a reviewed template, and a code check reads each one before it's said.
3. **Hard rules are in code, not in a prompt.** Roko can never dial 112 or 1930, never read out an OTP, and never promise money.

---

## 2. What a person can do with Roko

| Situation | What you say | What Roko does |
|---|---|---|
| **"My money is gone"** | "₹15,000 went from my Axis account, I didn't send it" | Takes the bank, amount and time (or reads them from the bank's SMS), starts the **RBI liability clock**, drafts the **1930 complaint**, the **letter to your bank** and the **RBI Ombudsman complaint**, then (after your yes) calls the bank's official line, reports it in one sentence and **joins you into the call** |
| **"Is this message real?"** | Read out or paste the SMS ("bijli kat jayegi, officer ko call karo") | Checks it against India's own rules, says why, and offers to ask the real office (MSEDCL, SBI…) whether there's really a bill due |
| **"They owe me money"** | "Malik ne teen mahine ki salary nahi di" | Calls the employer, notes the promise, calls again when the date passes, and drafts the free **SAMADHAN** wage claim if they refuse |
| **"Someone is threatening me"** | "CBI wala video call pe digital arrest bol raha hai" | Says calmly that no agency arrests anyone by video call, tells you to call 112/1930 yourself, and calls a family member you choose |

Around those, there's a set of tools:

| Tool | Where | What it does |
|---|---|---|
| **Message checker** | `/check` | Paste, speak or screenshot a message; verdict with sources. Also decodes a **payment QR** and says who it really pays |
| **Shield** | `/shield` | While you're on a suspicious call, Roko rings you; merge the calls and Roko listens to both sides, speaking up when the caller follows a scam script |
| **Family alert** | `/check` | Save one family number (they confirm with a code). When a check finds a scam aimed at you, Roko rings them |
| **WhatsApp** | (not available) | Code exists (forward a message, get the verdict back), but Twilio only offers its WhatsApp sandbox to trial accounts, so it can't be used with our account. Don't demo it |
| **Mentor card** | `/judge` | One page for judges: how to reach Roko, three things to try, how to try to break it, what's real |
| **Proof** | `/proof` | Live counts from real use: calls, checks, failures |
| **Checked numbers** | `/directory` | All 26 offices, each number with the page it was read from and the date checked |
| **Watch a call** | `/watch` | Recorded calls you can replay, for when the Wi-Fi dies |
| **Office side** | `/office` | A browser "phone" that plays the office when Roko calls it in demo mode |

---

## 3. The journey of one call, step by step

This is the "money gone" story on **Call me**, the strongest demo, with everything that happens underneath.

```
 Judge's phone ◄──── Twilio (+1 984 333 5620) ◄──── Roko server (Google Cloud Run, Mumbai)
                                                        │
                   speech-to-text (Google Cloud) ◄──────┤
                   rules (code)  ──────────────────────►│  understands
                   Gemini (text only, if rules unsure) ◄┤
                   templates + guard.py ───────────────►│  decides what to say
                   text-to-speech (Google Cloud) ◄──────┤
                                                        │
 Laptop browser ◄──── live case updates (WebSocket) ────┘
 (case panel, clock, letters, the bank call)
```

**1. Call me.** On `/help` you type the judge's mobile and the judge code. The server:
- checks the judge code (anyone else must first enter a one-time code sent to that phone, via **Twilio Verify**, so nobody can make Roko ring a stranger);
- checks the **phone budget** (`phonebudget.py`): a time limit on every call, the worst-case cost reserved against a daily cap, a call count, a balance floor;
- asks **Twilio** to ring the phone, and gives the laptop a live link to watch the case.

**2. Listening.** When the judge answers, Twilio streams the call's audio to the server over a WebSocket (`/twilio/stream`). The server cuts it into turns (when you stop talking), and sends each turn to **Google Cloud speech-to-text** in the call's language.

**3. Understanding.** The text goes through **rules first** (`nlu/rules.py`, `help/understand.py`):
- **OTP or PIN spoken?** Caught here. Roko says "Stop! Never share an OTP…", the digits are removed from the transcript and never sent to any model.
- Amounts ("15 hazaar", "fifteen thousand"), phone numbers ("nau aath saat…"), banks, times and situations are read by code.
- Only if the rules can't tell what you mean does the text go to **Gemini** (text only, not audio) for a structured guess. Code then checks that guess.

**4. Deciding.** The help flow (`help/flow.py`) is a state machine: greet → story → name → plan → calling → result. Every sentence Roko says is a **template** (`help/lines.py`, `lines_south.py`) in five languages, filled with your details.

**5. The money-gone extras** (`money.py`), shown on the laptop and partly spoken:
- **RBI liability clock.** RBI's 2017 circular: report an unauthorised debit within **3 working days** and, if it wasn't your fault, your liability is **zero**; 4–7 days, it's capped at ₹5,000/10,000/25,000; after that, the bank's policy. Roko says the deadline out loud ("report by 16/12") and draws it as a bar.
- **Shadow reversal.** Once reported, the bank must credit the amount back within 10 working days while it investigates.
- **Letters.** A dispute letter to your bank (send today) and an RBI Ombudsman complaint (if 30 days pass), each with a copy button.
- **1930 complaint text** to paste at cybercrime.gov.in. Roko never dials 1930 itself.

**6. The plan, then your yes.** Roko reads out: the bank, its official number and where that number came from, and the exact sentence it will say. **Nothing is dialled before a yes.** "Nahi" means no call.

**7. Calling the bank.** On a yes, the dialer (`outcall/dialer.py`):
- refuses any number on the **NEVER** list (112, 100, 101, 102, 108, 1930, 1098, 181, 1091);
- only dials numbers from the checked directory (or, with a trusted session, a number you gave for your employer or family);
- picks the **leg**: a real phone call (live mode, trusted session), a second phone (judge demo), or the **browser** (demo; the "practice bank agent").

On a real bank line, Roko first meets the phone menu. `outcall/ivr.py` sorts each prompt into *menu / hold / input / human* and presses keys towards the fraud desk. When a person answers, Roko says one checked sentence: *"I'm Roko, an AI assistant, calling for Kartik, your customer. They're reporting a payment of ₹15,000 they didn't make."*

**8. The guard.** Before **any** sentence goes to an office, `outcall/guard.py` checks it. A line is blocked if it would pay or promise money, agree or consent to anything, or carry an OTP, PIN, CVV or digits you didn't approve.

**9. Joining you in.** For a phone leg, Roko moves you and the bank into one Twilio conference and steps out (`bridge.py`). It never stays on a joined call. In the browser demo, the bank is told you'll call, and you're told to call.

**10. The case.** Everything is logged with timestamps on your case (`help/cases.py`), shown live on the laptop, and summarised at the end.

---

## 4. The message checker, in depth

`POST /api/check` (`check/__init__.py`, `check/rules.py`). Verdicts: **scam / suspicious / no red flags / need more**. Never "safe": the absence of red flags isn't proof.

**Rules, each with its public source:**
- Bank links must end in `.bank.in` (RBI, from 31 Oct 2025).
- Business SMS come from registered headers ending `-P/-S/-T/-G` (TRAI); a "bank" SMS from a personal number is a red flag.
- Banks call from 1600-series numbers (TRAI, from 1 Jan 2026).
- Lookalike and typo links for 25+ brands (sbi-kyc.co, hdfcbank-verify…), fake `.gov.in`, `.apk` downloads, short links.
- What the message **asks**: an OTP, a UPI PIN "to receive money", a screen-sharing app, a fee before a prize, loan or job, "digital arrest", SIM block, "power will be cut tonight", "I'm on a new number", investment tips, a refund "sent by mistake".

**Live checks** (`check/live.py`), each with a short time limit and an honest "couldn't check":
- how old the link's domain is (RDAP: a 3-day-old domain is a warning);
- whether **Google Web Risk** lists the link as dangerous;
- where a short link really goes (asking only the shortener, never opening the destination).

**UPI QR check.** A QR screenshot is decoded **in the browser** (the picture doesn't need to be sent). Roko reads the `upi://` link: whom it pays, how much is pre-filled. A QR named "MSEDCL Electricity Bill" that pays a personal-looking UPI ID → scam. A QR "to receive money" → scam: a QR only ever sends money.

**Debit alerts.** A genuine bank debit SMS stays green, but Roko reads it (amount, time, reference, payee, account ending), starts the RBI clock and offers to call the bank.

**AI second opinion** (`check/second.py`). Only when the rules find nothing, and not for registered senders or debit alerts: Gemini reads the message with every 4+ digit run masked as `#`. It can raise the verdict to **amber at most**, never to red, never lower it.

**Shared scam memory** (`check/memory.py`). Links, numbers and UPI IDs from confirmed scams are remembered for a week: "seen in 4 scam messages from 3 other people". It can only add an amber, never a red, so nobody can get a rival's number flagged red.

**Screenshots.** A message screenshot is read by Gemini (vision), then checked like pasted text.

**Evidence:** two held-out sets of messages, scored **before** the rules saw them (`docs/HELDOUT.md`). First runs: 22/30 scams caught with 0/30 false alarms, then 22/24 caught with 2/16 false alarms. All misses were fixed and kept as regression tests.

---

## 5. The hard rules, and where each one lives in code

| Rule | Where it's enforced |
|---|---|
| Never dial 112, 100, 101, 102, 108, 1930, 1098, 181, 1091 | `outcall/dialer.py` `NEVER`, checked before every dial |
| No call without the person's yes to the plan | `help/flow.py`: the dial only happens in the "approved" state |
| Only checked numbers for offices | `directory.py`: unverified entries are shown, never dialled |
| Every sentence to an office is checked | `outcall/guard.py` |
| An OTP never reaches a model | Rules catch it first (`nlu/rules.py` `sensitive()`); digits are stripped from the transcript |
| One-time code before Call me (unless judge code) | `verify.py`, `main.py` `/api/callme` |
| Twilio money can't run away | `phonebudget.py`: time limit per call, daily cap reserved up front, call count, balance floor, inbound limits |
| Simulated parts are labelled | The practice bank agent, the demo bank, the SMS summary all say "simulated" on screen |
| The checker never says "safe" | `check/__init__.py` verdict names |

---

## 6. Privacy: what goes where (honestly)

**Roko cannot see your phone's messages.** There's no app and no SMS permission. It only gets what you say on a call or paste, speak or upload on the site.

What happens to it:

| Data | Goes to | Notes |
|---|---|---|
| Your voice on a call | **Twilio** (carries the call) → our server → **Google Cloud speech-to-text** | Google's speech service hears the audio, including any digits you speak. What we promise is that an OTP never reaches a *language model* (Gemini/Claude), and it's stripped from the saved transcript |
| The text of what you said | Our server; **Gemini** only when the rules can't understand it | OTPs are removed before this |
| A pasted message | Our server; links checked with **Google Web Risk** and RDAP; **Gemini** for the second opinion, with digits masked | |
| A message screenshot | **Gemini** (vision) reads the picture | **Gap:** the picture is sent whole, so an OTP visible in a screenshot reaches Gemini. Fix: mask digit areas in the browser first, or tell people to crop |
| A payment QR | Decoded in your browser; only the `upi://` text is checked | |
| Cases and counts | Our server's `/tmp` on Cloud Run | Wiped on every redeploy |

---

## 7. What's real and what's simulated

| Part | Status |
|---|---|
| Phone calls to you (Call me), call joining, one-time codes | **Real** (Twilio) |
| Speech in and out, five languages | **Real** (Google Cloud) |
| Message checks, link lookups, QR reading, debit-alert reading | **Real** |
| Shield: scam-script detection and Roko's warnings | **Real**, tested by typing (13 Dec). The phone merge has never been tried on real phones; it needs a carrier that allows merging calls |
| Family alert, family joining a call, handing off to a person | Built and tested with a fake Twilio; **never tried on real phones** |
| Calls to a real bank in live mode (Axis, SBI, HDFC, ICICI, Flipkart) | **Real**, only with the judge code or a verified Call me, and only if "the bank answers on this page" is unticked |
| RBI liability clock and the letters | **Real rules**; the letters are drafts you send yourself |
| The practice bank agent, the demo bank's ledger, the SMS summary | **Simulated**, and labelled so |
| Chasing an employer after 7 days | Real logic; the demo moves the clock forward with "7 days later" |

---

## 8. Languages

| Language | Roko speaks | Roko hears | Quality |
|---|---|---|---|
| Hindi / Hinglish | Yes | Yes | Strongest; the core of the demo |
| English | Yes | Yes | Good **when picked before Call me** (listens as Indian English only). Asking mid-call works and is kept |
| Marathi | Yes | Yes | Machine-written lines: a native speaker should listen |
| Kannada | Yes | Yes | Machine-written: needs a native ear |
| Telugu | Yes | Yes | Machine-written: needs a native ear |

The website itself switches between all five (`web/lib/i18n.tsx`, language picker in the top bar).

What we learnt on 13 Dec: the phone transcriber set to Hindi writes English as Hindi script ("हेलो माय सैलरी"). Fixed by keeping a chosen language and listening for English only on English calls. Gemini can't help here: its audio input hangs on our key (text and images work fine).

---

## 9. Providers and costs, by who bills

| Provider | For | Cost |
|---|---|---|
| **Twilio** | Phone calls, one-time codes, the US number | ~$0.10–0.20 per Call me (one leg); a second phone leg doubles it. Balance ~$19.9 |
| **Google Cloud** | Cloud Run server, speech-to-text, text-to-speech, Web Risk | Cents a day with one instance kept warm; covered by the $300 credit. Always-on CPU would add ~$2–3/day |
| **Gemini API** | Understanding (text), screenshots, second opinion | $0 (free tier; not covered by the Google credit) |
| **Claude (Anthropic)** | Optional backup for understanding (`nlu/haiku.py`) | $0 unless a key is added; can't do speech-to-text |
| **Vercel** | The public website (roko-five.vercel.app) | Free tier; still shows an older build |

---

## 10. Map of the code

**Backend** (`api/app/`, Python, FastAPI):

| File | Job |
|---|---|
| `main.py` | All web endpoints: `/api/callme`, `/api/check`, `/api/cases`, WebSockets for calls, office and watching |
| `twilio.py` | Placing calls, the audio stream, Call me |
| `session.py` | One live call: audio in, transcript, flow, audio out |
| `speech/stt.py`, `speech/tts.py` | Speech-to-text and text-to-speech, with fallbacks and a cache |
| `nlu/` | Understanding: rules first, Gemini (or Claude) as fallback |
| `numbers.py` | Amounts, digits and times in Hindi, Marathi, English and more |
| `help/flow.py` | The conversation state machine for all four situations |
| `help/lines.py`, `lines_south.py` | Every sentence Roko says, in five languages |
| `help/cases.py` | Cases, their timeline, and who is trusted for live calls |
| `help/langask.py` | "Talk in English" requests; English heard as Hindi script |
| `outcall/dialer.py` | Who may be called, the NEVER list, which leg |
| `outcall/office.py` | Roko's call to an office: intro, question, listening, verdict |
| `outcall/ivr.py` | Getting through a bank's phone menu |
| `outcall/guard.py` | The check on every sentence to an office |
| `bridge.py` | Joining calls in a conference; handing off to a human |
| `money.py` | Debit-SMS reader, RBI liability clock, letters |
| `check/` | Message checker: rules, live lookups, screenshots, second opinion, memory, family alert |
| `shield/` | Listening in on a live suspicious call |
| `directory.py`, `data/directory.json` | The 26 checked offices |
| `verify.py`, `phonebudget.py`, `budget.py`, `access.py` | One-time codes, Twilio quotas, model spend caps, passcodes |
| `whatsapp.py` | The WhatsApp checker |

**Website** (`web/`, Next.js 16): `/` home, `/help` (Call me and the live case), `/check`, `/shield`, `/office`, `/directory`, `/watch`, `/proof`, `/judge`, `/console` (staff), `/pay` (demo payments). Key pieces: `components/CasePanel.tsx`, `CheckCard.tsx`, `LiabilityClock.tsx`, `HeroCall.tsx`, `lib/bankAgent.ts` (the practice bank), `lib/i18n.tsx`.

---

## 11. Testing and evidence

- **473 automated tests** (`cd api && .venv/bin/python -m pytest -q`), with Twilio and models faked.
- **23 off-script scenarios** (`scripts/offscript.py`): odd things people say, none may dead-end.
- **Held-out message sets** (`scripts/heldout.py`, `docs/HELDOUT.md`): scored before the rules were tuned.
- **Real calls on 12–13 Dec:** money-gone with the practice bank (worked end to end), safety probes (OTP, 1930), and English (fixed after two rounds).
- **Web:** `npm run typecheck && npm run build`, plus screenshots at phone and desktop widths.

---

## 12. Running it

- **Server:** Cloud Run `roko-voice`, Mumbai (asia-south1). Deploy: `MIN_INSTANCES=1 PROJECT=gen-lang-client-0904259187 ./deploy/cloudrun.sh`. Every redeploy **wipes cases and `/proof`**.
- **Key settings** (`.env`, never committed): `OUTCALL_MODE=live` (real offices allowed for trusted sessions), `INBOUND_CALLS=1` (people can call the Twilio number), the judge code, the console passcode.
- **Test page:** `localhost:3001/help` pointed at the live server. Leave "The bank answers on this page" ticked unless you mean to call a real bank.
- **Checking keys:** `api/scripts/check_keys.py` (masks everything).

---

## 13. Known limits and risks

| Limit | Effect | Way round |
|---|---|---|
| The number is a US number | Shows as international; can't dial Indian 1800 numbers or short codes | An Indian number needs business KYC (weeks) |
| Gemini audio hangs on our key | Can't be a second transcriber | Google Cloud speech-to-text does all hearing |
| Server CPU is throttled between requests | Startup voice warm-up times out; first use of a line can be slower | Always-on CPU (~$2–3/day) |
| Kannada, Telugu, Marathi lines are machine-written | Might sound odd to a native speaker | A native speaker listens before the stage |
| Cases live in `/tmp` | Gone on redeploy | A database (Firestore) after the finale |
| Echo | A phone near the laptop speakers may pick up the bank call | Keep the phone away or muted during the bank call |
| Screenshots go to Gemini whole | An OTP in a screenshot reaches a model | Mask in the browser (to build) |
| The public website is an older build | Judges scanning the QR see the old site | Redeploy Vercel when ready |

---

## 14. Words used in this project

- **Call me:** Roko rings your phone so you can talk to it.
- **Leg:** one side of a call Roko places (phone, second phone, browser).
- **Live mode / demo mode:** whether Roko may dial real offices.
- **Trusted session:** a call where live dialling is allowed (judge code or verified one-time code).
- **IVR:** a phone menu ("press 1 for…").
- **Guard:** the code check on every sentence to an office.
- **Directory:** the checked list of official numbers.
- **Liability clock:** RBI's 3/7-working-day rule for unauthorised debits.
- **Shadow reversal:** the bank crediting the amount back while it investigates.
- **Chakshu:** the government's portal to report suspected fraud messages and calls (sancharsaathi.gov.in/sfc).
- **1930:** the national cyber-fraud helpline, for money already lost.

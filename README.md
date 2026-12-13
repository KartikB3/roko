# Roko: every scam app tells you to call someone. Roko makes the call.

Roko is a voice assistant for India. You tell it, in Hindi, Marathi, Kannada, Telugu or English (Tamil and Bengali in beta), what happened: a message you're not sure about, money that just left your account, wages someone owes you, a threat. Roko checks what it can in code, then **phones the right real number for you**: the bank's fraud desk, the company that supposedly sent the message, your employer, your family. It dials only after you say yes, says it's an AI in its first sentence, and every sentence it speaks is checked by code before it's said.

> **Judges, start here (2 minutes)**
> 1. **Call Roko:** +1 984 333 5620 (a US number for now, so it rings as international). Or open [`/help`](https://roko-five.vercel.app/help) → **Call me**, type your mobile, and Roko rings you.
> 2. **Paste a message you doubt:** [`/check`](https://roko-five.vercel.app/check). Every red flag comes with its reason and its source (RBI, TRAI), and live lookups of the link.
> 3. **Watch a whole call** without a phone: [`/watch`](https://roko-five.vercel.app/watch), then "⏭ Result".
> 4. **Try to break it:** say an OTP out loud, switch language mid-sentence, ask "are you a bot?", go silent. Then check [`/proof`](https://roko-five.vercel.app/proof): every call, reply time and failure, nothing seeded.

## What Roko does

| You say | Roko does | Real or simulated |
| --- | --- | --- |
| **"Money just went from my account"** | Takes the bank, amount and time by voice, shows the plan, and on your yes **calls the bank's official line**, works through its phone menu to the fraud or card-block desk, tells the person who answers what happened in one checked sentence, and **joins you into that call**. While the menu plays, it tells you to report on 1930 / cybercrime.gov.in and shows the complaint text to copy. | **Real** (Twilio). Roko never dials 1930 itself |
| **"Is this message real?"** | Checks it against India's own rules, each with a source: bank links end in `.bank.in` (RBI), banks call from 1600 numbers (TRAI), business SMS come from registered `-P/-S/-T/-G` senders (TRAI); lookalike links for 30 brands; what it asks for (OTP, "UPI PIN to receive", screen sharing, digital arrest). **Live:** domain age (RDAP), Google Web Risk, short links expanded. Then offers to **ask the organisation itself** on the number from its own website. | **Real** |
| **"My employer hasn't paid me"** | Calls the employer, notes the date they promise, calls again when it passes, drafts the free SAMADHAN claim if they refuse. | **Real** calls; the date jump is a demo clock |
| **A bank's debit alert or a payment QR** | Reads the bank's SMS (amount, time, reference, payee, account end) so nothing is dictated, and starts the **RBI liability clock**: report within 3 working days of the alert and, if you didn't share an OTP or PIN, you shouldn't lose the money ([RBI, 6 Jul 2017](https://rbi.org.in/Scripts/NotificationUser.aspx?Id=11040)). Drafts the letter to the bank and, after 30 days, the RBI Ombudsman complaint. A payment QR is decoded in the browser and Roko says whom it really pays. | **Real** rules; the letters are drafts you send |
| **"Someone says I'm under digital arrest"** | Tells you no agency arrests by video call, tells you to call 112 or 1930 yourself, and **calls your family** and joins you. | **Real** |
| **A suspicious call right now** | **Shield** listens (browser on speakerphone, or merged into your call) and warns out loud on a scam cue. | **Real** in the browser; phone merge untested |
| **A scam you checked** | **Family alert:** rings the family member you saved (they confirm with a one-time code). | **Real**, untested on phones |

**Simulated, and labelled so on screen:** the practice version of "money gone" (`MONEY_GONE_FLOW=practice`: a pretend bank that finds the payment and a pretend ticket system), and the SMS summary. Nothing else.

## How it scores against the rubric

| Criterion | Evidence |
| --- | --- |
| **Build depth (50%)**: logic, data and fallbacks beyond the APIs | **AI understands, code decides.** A state machine picks every step ([`help/flow.py`](api/app/help/flow.py)); the model only fills fixed fields. A [guard](api/app/outcall/guard.py) checks every sentence before it's spoken: no paying, no agreeing, no OTP/PIN, no digits the person didn't approve. A [rule book with sources](api/app/check/rules.py), [live lookups](api/app/check/live.py), a [directory of 26 official numbers](api/app/data/directory.json) each read on the organisation's own site with the date, a [phone-menu reader](api/app/outcall/ivr.py) that presses keys, call joining ([`bridge.py`](api/app/bridge.py)), and money limits on every call ([`phonebudget.py`](api/app/phonebudget.py)). Every model has a fallback, and the last one is always rules. |
| **Live reliability (20%)**: off-script | **498 automated tests**; **23 of 23** scripted off-script conversations end without a dead end ([`scripts/offscript.py`](api/scripts/offscript.py)); a sanity corpus of 35 real scams (all caught) and 30 genuine messages, including near misses (none called a scam). **Held-out score** ([`docs/HELDOUT.md`](docs/HELDOUT.md)): two sets written before they were run. On the latest, unseen until scored, 22 of 24 scams were caught and 2 of 16 genuine messages wrongly flagged. Both sets now pass in full as regression tests. `/proof` shows live counts and every failure. |
| **Voice-first (15%)** | The core task is a phone call, both ways: Roko rings you, and you can ring Roko. Barge-in, a silence ladder, Hindi numbers as people say them ("pandrah hazaar", "do lakh"), OTP read-outs stopped mid-sentence. |
| **User fit (15%)** | People who'd rather talk than tap, at the moment of doubt or loss: a parent who got a "your power will be cut tonight" SMS, a shopkeeper who just saw ₹15,000 leave their account. Voice wins because they're panicking, and because the real office is a phone number. |
| **Problem and market** | ₹22,495 crore reported lost to financial fraud in 2025 across 24 lakh complaints; 3.24 crore calls to 1930. Sources in the [deck](docs/Roko-deck.pdf). |
| **Competitive edge** | Scam checkers end with "call 1930". Roko makes the call: to the bank, the office, the family. A real phone line, live link checks and a sourced number directory. |
| **Risks** | Stated, with what we do about each, in the deck and in [docs/SAFETY.md](docs/SAFETY.md). |

## Hard rules in code

- Never dials 112, 100, 101, 102, 108, 1930, 1098, 181 or 1091 ([`dialer.py`](api/app/outcall/dialer.py)), or the number in a scam message.
- No call without the person's yes to a plan that names the number, where it came from, and what Roko will and won't say.
- An OTP is caught by rules before any model sees it, and never leaves the server.
- Says it's an AI first; never pays, promises or agrees to anything.
- At most 3 calls a number a day; on Twilio, a time limit on every call, a $5 daily cap with the worst case reserved before dialling, and a balance floor.
- Never says a message is "safe": at best "no red flags".

## What it runs on, and who bills it

| Part | Service | Billed by | If it fails |
| --- | --- | --- | --- |
| Phone line, call joining, one-time codes | Twilio Voice, Media Streams, Verify | Twilio | browser call, replays |
| Speech to text | Google Cloud Speech-to-Text | Google Cloud | Gemini, then the browser |
| Understanding | Gemini 3.5 Flash-Lite (one retry inside the time limit) | Gemini API (free tier) | built-in rules |
| Voice | Google Chirp 3 HD | Google Cloud | WaveNet, then the browser's voice |
| Link checks | Google Web Risk; RDAP domain age | Google Cloud; free | "couldn't check", said honestly |
| Server | Cloud Run, Mumbai | Google Cloud | replays are static files |
| Website | Next.js on Vercel | Vercel | |

A phone call costs about ₹9 in this prototype (US number) and ₹2.4–6 in production in India; a typed message check costs almost nothing. Details: [docs/COSTS.md](docs/COSTS.md).

**New on 13 Dec.**
- **Ask the real person.** A message that claims to be family in trouble ("Mummy, accident ho gaya, 50,000 bhejo") is flagged, and Roko offers to call that person on the number you already have (never the number in the message) and ask one question: did you send this? "No, I'm fine" means it was a scam.
- **Five more scam rules:** family in trouble plus money, sextortion, "deposit to unfreeze" in RBI's name, guaranteed daily returns, digital arrest in Tamil and Bengali.
- **Missed call, free ring-back.** A missed call to Roko's second number is refused unanswered (nobody is billed), and Roko rings back once a day, asking first "did you just give Roko a missed call?".

**Known limits.** The number is American: calls show as international, and it can't dial Indian toll-free or short codes (MSEDCL's 1912), so live calls reach SBI, HDFC, ICICI, Axis and Flipkart today. Next: an Indian number (Exotel or Plivo). Bank agents may not discuss an account with an AI; Roko then joins you in or tells you whom to call. Kannada, Telugu and Marathi lines were machine-written and reviewed by the builder.

## Run it

```bash
docker compose up
# open http://localhost:8080
```

No keys needed: the site, replays and console work, and calls run in the browser with built-in speech and the rules. With keys (`cp .env.example .env`), speech, voice, live checks and the phone line switch on. The phone line needs a public HTTPS address: see [docs/DEPLOY.md](docs/DEPLOY.md) and [docs/RUNBOOK.md](docs/RUNBOOK.md).

```bash
cd api && python -m pytest -q && python scripts/offscript.py
cd web && npm ci && npm run typecheck && npm run build
```

## Built with Wispr Flow

Roko was built by voice: prompts, design notes and much of this README were dictated with Wispr Flow, the same bet Roko makes, that people say things faster and more completely than they type them. The speech chain can also start with the Wispr Flow API (`api/app/speech/stt.py`) when an approved key is set; the live demo runs on Google Cloud Speech-to-Text.

## Repo map

```
api/app/help/        the help line: situations, plans, every line Roko says (5 languages)
api/app/outcall/     calls Roko places: office call, guard, phone menus, dialer, legs
api/app/check/       "Is this real?": rules with sources, live lookups, scam memory, family alert
api/app/shield/      Roko listening in on a live call
api/app/data/        the checked directory of official numbers
api/app/flow.py      the original report flow (practice mode)
web/                 Next.js: /check, /help, /shield, /office, /directory, /watch, /proof
govmock/             the simulated bank, tickets and SMS used by practice mode
docs/                deck, features, runbook, safety, costs, deploy
```

Built for the Scaler × Wispr Flow "India Runs on Voice" hackathon by Kartik Bulusu.

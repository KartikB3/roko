# Roko: not sure it's real? Roko calls the real office for you

> **Judges, start here (2 minutes)**
> 1. **Watch** the three cases: [`/watch`](https://roko-five.vercel.app/watch) → "⏭ Result" jumps to the outcome.
> 2. **Try it**: [`/help`](https://roko-five.vercel.app/help) → demo drawer → "Fake electricity SMS". Or type your mobile in **Call me** (judge code needed) and Roko rings your phone.
> 3. **Play the office** on a second phone: [`/office`](https://roko-five.vercel.app/office).
> 4. **Check the numbers**: [`/directory`](https://roko-five.vercel.app/directory) (every number with its official source and date) and [`/proof`](https://roko-five.vercel.app/proof) (counts from real calls, failures included).
> 5. **Try to fool the bank**: [`/pay`](https://roko-five.vercel.app/pay), then lie about the amount on [`/live`](https://roko-five.vercel.app/live).
>
> What's decided and built, with status: [`docs/FEATURES.md`](docs/FEATURES.md). Setting it up end to end: [`docs/RUNBOOK.md`](docs/RUNBOOK.md). The live link shows these pages once this branch is deployed.

Roko is a voice AI that makes the phone call people can't or won't make. Tell it what happened, in Hindi, Marathi, English or a mix:

- **"Is this real?"** A "your power will be cut tonight, call this number" SMS, a "KYC pending" message, a "parcel held" text. Roko finds the organisation in a **checked directory of official numbers**, shows you exactly who it will call, on which number, where that number was checked, the one question it will ask and what it will never say, and calls only after you say yes. On the call it says it is an AI first, asks that one question, and tells you the answer: fake, real, or "call them yourself".
- **"They owe me."** Unpaid wages, a deposit, a refund. Roko calls the employer on the number you give, asks by which date you will be paid (and mentions that monthly wages are due by the 7th of the next month), and **chases**: when a promised date passes it asks again, and if they refuse it drafts your free claim for the government's SAMADHAN portal.
- **"I'm being threatened."** A fake CBI officer on a video call, a "digital arrest". Roko tells you no real agency does this, gets you off that call, and **calls someone in your family** to be with you. It never dials 112 or 1930 itself; it tells you to.
- **"Money's already gone."** Roko hands over to the original report flow below, which files the bank freeze request in minutes.

**Why voice, and why a call.** The people most targeted are the least able to check: elders, migrant workers, small shop owners, people who don't read English. Most scams work because the real office is hard to reach and the fake one picks up first. Roko reverses that: it reaches the real office for you, and every number it dials was read on the organisation's own site or a government page.

The original flow is still here: Roko as an AI first responder for financial fraud. A victim calls, tells the story, and Roko files the bank freeze request within minutes, asks only for what is missing, confirms the payment with one "haan" instead of 12 spoken digits, takes spoken consent and sends the acknowledgement number by SMS. One officer supervises many calls from a live console.

- **Demo video (3 min):** _link added at submission_
- **Live link:** https://roko-five.vercel.app (shows v1 until this branch is deployed; then start with **Roko calls for you** and a scripted demo, which plays the person and the office in one page, or untick the box and open **Office side** on a second phone to play the office yourself)
- **Deck:** [`docs/Roko-deck.pdf`](docs/Roko-deck.pdf)
- **What's decided and built:** [`docs/FEATURES.md`](docs/FEATURES.md) (the central demo, supporting features, status)

## Run it

```bash
docker compose up
# open http://localhost:8080
```

No keys are needed. Without a `.env`, the landing page, every replay and the officer console work, and **Try it live** runs a real call in no-key mode: the browser's own speech recognition and voice (Chrome), the rule-based parser and the simulated bank and ticket systems. You can also type replies.

With keys, live calls use server speech-to-text (Gemini, or Google Cloud Speech-to-Text on the Google key alone; the live demo runs on Cloud Speech-to-Text), Claude Haiku 5.5 for understanding and Google Chirp 3 HD voices:

```bash
cp .env.example .env    # add ANTHROPIC_API_KEY, GOOGLE_TTS_API_KEY and optionally GEMINI_API_KEY
docker compose up --build
```

The phone channel needs a public HTTPS address for Twilio, so it runs on the deployed server, not on localhost. See [docs/DEPLOY.md](docs/DEPLOY.md).

## What works today

**v2: Roko calls the office for you** (`api/app/help/`, `api/app/outcall/`, `web/app/help`, `web/app/office`)

- [x] Help line that sorts a call into four situations and asks only what that situation needs
- [x] Checked directory (`api/app/data/directory.json`): 25 entries (electricity companies, banks, telecoms, India Post, RBI Ombudsman, consumer, labour and senior-citizen helplines), each with its source page and the date it was checked. 21 are read on the organisation's own site or a government page; 4 seen only on third-party pages are marked unverified and never dialled. Known answers (TRAI never disconnects numbers; no agency arrests on a video call) are given without a call, with the advisory cited
- [x] The plan, before anything is dialled: office, number, source and date checked, the exact question in the person's language and in English, what is shared about them, and what Roko will never do. A spoken "haan" or a tap approves it
- [x] The call itself, decided by code: Roko says it is an AI and for whom, asks the approved question, handles "who is this?", "hold on", "tell me the OTP" (refuses and hands back to the person), "you pay now" (refuses), asks up to twice more if unclear, and asks for a reference number
- [x] **A safety check on every sentence Roko says on a call** (`api/app/outcall/guard.py`): no paying, transferring or promising money, no agreeing, accepting or signing, no OTP/PIN/CVV/password, and no digits the person did not approve. A blocked line is replaced, logged and counted on screen
- [x] The reply is read by code into one answer (no such bill / bill unpaid / account holder only / a date / refused / already paid / coming); a model may read it too when a key is set, but its amounts, references and dates count only if they were actually said
- [x] Follow-up: a promised date becomes a next-check date; the demo's "Jump to" button moves the case clock, Roko calls the employer again, and drafts the SAMADHAN claim when they don't pay
- [x] Family call for threats, with the person's yes; Roko never dials 112, 100, 108, 1930, 1098, 181 or 1091 (`api/app/outcall/dialer.py`)
- [x] Call-back: if the person hangs up while Roko is on the call, the answer comes back by a call (phone, Twilio) or on the case page (browser)
- [x] Office side (`/office`): the demo office line. A signed join link rings any phone or tab; you answer and play MSEDCL, the employer or the family member, by voice or quick replies. With Twilio and `OFFICE_TEST_NUMBER` set, the call rings a real phone in the room instead
- [x] **Call me:** a judge types their mobile on `/help`, and Roko rings it (Twilio, outbound). An optional second phone plays the office or the family member. The page watches the call live. Needs the judge code; Indian mobiles only; never emergency numbers; a few calls a number a day
- [x] The number in a scam message is flagged and struck through next to the office's official number, and Roko says not to call it
- [x] Recorded runs of the three v2 cases (`/watch`), with 1×/2×/4× and "⏭ Result", playable with the server down
- [x] Live mode (`OUTCALL_MODE=live`): only checked directory numbers, at most 3 calls a number a day. Short codes (1912) and Indian toll-free numbers need an Indian carrier, so live mode refuses them rather than fail quietly

**v1: the report flow** (unchanged, now reached from the help line when money is already gone)

- [x] Browser call in Hinglish, English and Marathi: microphone with turn detection, interruptions (barge-in), keypad entry, typed replies
- [x] Phone call through a Twilio number over Media Streams (8 kHz audio both ways, barge-in with `clear`); built and tested, the public number opens for the Round 3 finale
- [x] **Bank match: confirm, don't dictate.** Once amount, time and bank are known, the (simulated) bank finds the debit from the registered mobile, amount and time window, and the caller confirms it with one yes. If there is no match, Roko reads the UTR back in groups and accepts partial corrections ("nahi, aakhri 7 hai")
- [x] Officer console: complaint card whose fields turn red, amber, green or grey (missing, heard, confirmed, unverified), golden-hour timer, bank-match panel, scammer-list badge, filing status with acknowledgement number, transcript with English translation, decision log, take over, export case
- [x] Real-life failure handling: noise (asks again for that one detail only), wrong-length numbers (says what is wrong, offers the keypad, then marks unverified so filing never waits), OTP/PIN/CVV read-outs (stopped and removed before any log or model sees them), language switches mid-call, distress (slower voice), threats or a request for a human (immediate handoff), silence (5 s, 15 s, 30 s), 6-minute limit
- [x] Call recording and replay: every call leaves an event log (plus audio clips with keys) that the replay player runs; replays are static files, so they play even when the voice server sleeps
- [x] Simulated ticket system (NCRP/CFCFRMS-style), bank lookup, SMS gateway and scammer registry, all labelled "Simulated", behind the same contracts a real integration would use
- [x] Cost guard for the public link: 3 live calls per visitor per day, a $5 daily spend cap, past which the site offers replays, and hard caps per provider (Anthropic $2, Gemini $3, Google Cloud $5); past a cap Roko stops calling that provider and falls back down its chain
- [x] 174 tests and CI (the v2 help line, "Call me" with a faked Twilio, office calls, the safety check, the dialer's refusals and the whole demo path through the API and the office WebSocket are covered): the call flow end to end in three languages, spoken numbers (हज़ार, lakh, डेढ़, साढ़े), digits spoken in Hindi, Marathi and English, validators, the API over WebSockets, a whole phone call over the Twilio protocol with fake speech services; GitHub Actions also builds and boots the Docker stack with no `.env`

**Not yet:** an Indian carrier (Exotel or Vobiz) so live mode can dial short codes and toll-free numbers; a scheduler that runs follow-ups daily instead of the demo clock; bridging the family member into the person's phone call; more directory entries, checked by a person on a schedule; WhatsApp.

## How it works

### v2: a call Roko places

```
 person ─ help line (phone or browser) ─▶ HelpFlow (api/app/help/flow.py)
                                           situation → details → PLAN ──"haan"──▶ dialer
                                                                                   │
            checked directory ◀── only numbers from here, or the person's own contact
                                                                                   ▼
                                         OfficeCall (api/app/outcall/office.py)
                     INTRO "I'm an AI, calling for Kartik" → ASK → LISTEN ⇄ CLARIFY / HOLD → REF → BYE
                     every line → guard.py   every reply → hear.py (one structured answer)
                                                                                   │
             office leg: browser office page (/office, signed link) or Twilio phone stream
                                                                                   ▼
                                   answer → the person (in the call, or by call-back)
                                   follow-up ladder → ask again → SAMADHAN claim draft
```

### v1: the report flow

```
 Caller ── phone (Twilio Media Streams, 8 kHz) ─┐
        └─ browser (mic, WAV turns over WS) ────┤
                                                ▼
                                  ┌──────────── API (FastAPI) ────────────┐
 every turn:  1 speech-to-text    │ Google Speech → Gemini 3.5 Flash-Lite  │
                                  │ → Gemini 3.8 Flash                     │
              2 OTP check         │ rules: an OTP never reaches a model    │
              3 understanding     │ Claude Haiku 5.5 → Gemini → rules      │
              4 validation        │ code checks every number and name      │
              5 call flow         │ fixed state machine decides the step   │
              6 voice             │ reviewed line → Chirp 3 HD (cached)    │
                                  └──────┬──────────────────────┬──────────┘
                                         │                      │
                       simulated systems (govmock)       officer console (WS)
                       tickets · bank lookup · SMS ·     recorder → replays
                       scammer registry
```

**AI understands, code decides.** The models only turn speech into text and text into strict JSON fields. A fixed, tested state machine (`api/app/flow.py`) decides every step; every line Roko says comes from reviewed templates in each language (`api/app/templates.py`); code validates every number before it is used, and a model's digits are accepted only if they were actually spoken. The flow:

`GREET → STORY → SAFETY → ASK ⇄ CONFIRM → CONSENT → FILE → ACK → END`, with exits from any step to an officer handoff, the OTP stop and the silence ladder. Roko files once the amount, time and bank are confirmed **and** there is one identifier: a bank-matched transaction, a UTR, or the scammer's UPI ID or phone.

More in [docs/DESIGN.md](docs/DESIGN.md).

## Built with Wispr Flow

- **How it was built:** Roko was built by voice. Prompts, design notes and this README were dictated with Wispr Flow, the same idea Roko rests on: people say things faster and more completely than they type them.
- **In the product:** Roko's speech-to-text chain starts with the **Wispr Flow API** (`api/app/speech/stt.py`): each caller turn goes to Wispr as 16 kHz WAV, with Hindi, Marathi and English as the expected languages and helpline words (UPI, OTP, UTR, bank names) as dictionary context. If Wispr fails or is slow on a turn, Google Cloud Speech-to-Text takes that turn, so a call never breaks. The Wispr API is by approved access; it switches on when `WISPR_API_KEY` is set. The live demo runs on Google Cloud Speech-to-Text until that key is in place.

## Outside services, cost and risk

| Service | Used for | Price (30 Nov 2026) | If it fails |
|---|---|---|---|
| Gemini 3.5 Flash-Lite / 3.8 Flash | speech-to-text fallback, backup understanding | $0.50 per million audio tokens in (about ₹5.5 an hour of audio) | next model, then Cloud Speech-to-Text |
| Claude Haiku 5.5 | understanding, strict JSON | $0.10 in, $0.50 out per million tokens | Gemini, then the rule-based parser |
| Google Chirp 3 HD | Roko's voice | $30 per million characters; fixed lines are cached | WaveNet, then the browser's voice |
| Twilio | phone number and audio stream | $1.15 a month + $0.0125 a minute | browser calls and replays |
| Cloud Run, Vercel | voice server, web and replays | free tiers; about $4.50 to keep one instance warm while judging | replays are static and keep working |

A prototype phone call costs about ₹9 and a production call in India ₹2.4–6. At 1930's volume (32.4 million calls a year) that is ₹8–20 crore a year, under 0.1% of what was reported lost in 2025. Details in [docs/COSTS.md](docs/COSTS.md).

## Safety and privacy

- Roko never asks for an OTP, PIN or CVV; if a caller starts reading one out, Roko stops them, and the digits are removed before the transcript, the logs or any model sees them.
- Roko places a call only after the person hears the plan and says yes, only to a checked official number or a contact the person gave, says it is an AI first, and never shares an OTP, PIN or ID or agrees to anything. Every sentence passes a code check before it is spoken. It never calls 112 or 1930, and never calls the person unless they asked it to call back.
- Roko never asks for money, and every report call still ends with the warning that "refund recovery" calls are the next scam.
- Consent is spoken and recorded before filing. Caller numbers are masked on every screen, log and replay; only the last four digits of an account are ever stored.
- Every decision is in the event log, and replays and simulated systems are labelled as such everywhere they appear.

See [docs/SAFETY.md](docs/SAFETY.md).

## Repo map

```
docker-compose.yml   proxy (Caddy :8080), web, api, govmock
.env.example         every key, left blank
api/                 FastAPI: channels, pipeline, understanding, flow, templates, recorder, tests
  app/help/            v2 help line: situations, plans, cases, follow-ups, every line Roko says
  app/outcall/         v2 calls Roko places: the office call, the safety check, reading replies, dialer, legs
  app/data/directory.json  the checked directory of official numbers
  app/access.py        console passcode, judge code, signed per-call links
  app/flow.py          the report flow (state machine)
  app/nlu/             Haiku → Gemini → rules, and the code that validates their output
  app/speech/          Gemini STT, Google TTS, mu-law codec, turn detection
  app/session.py       one live call, any channel
  app/twilio.py        phone channel
  scripts/             seed replays, publish a recorded call as a replay
govmock/             simulated ticket system, bank lookup, SMS and scammer registry
web/                 Next.js: landing, Roko calls for you, office side, checked numbers, watch a call, report flow, console
  public/replays/      replays served as static files
deploy/              Cloud Run build and deploy
docs/                design, costs, safety, deployment
```

## Tests

```bash
cd api && pip install -r requirements-dev.txt && python -m pytest -q
cd web && npm ci && npm run typecheck && npm run build
```

Built for the Scaler × Wispr Flow "India Runs on Voice" hackathon by Kartik Bulusu. No code was copied from other entries; the ideas this version answers are credited in the pitch.

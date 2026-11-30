# Roko: say what happened, Roko stops the money

Roko is an AI first responder for financial fraud in India. A victim calls, tells the story in Hindi, Marathi, English or a mix, and Roko files the bank freeze request within minutes. It asks only for what is missing, confirms the payment with one "haan" instead of 12 spoken digits, takes spoken consent and sends the acknowledgement number by SMS. One officer supervises many calls from a live console and can take over with the full context.

**Why voice.** Victims find out with the phone still in their hand: scared, often elderly, often not comfortable reading English. Telling the story takes two minutes; typing a 12-digit transaction ID in that state does not happen. A call works on any phone, even one without data. Banks can still hold stolen money if it is reported fast, ideally within the first hour, but in Mumbai victims averaged 15 attempts to reach the 1930 helpline and one call in four was answered. In 2025, Indians filed 24,02,579 financial-fraud complaints and reported ₹22,495 crore lost.

- **Demo video (3 min):** _link added at submission_
- **Live link:** https://roko-five.vercel.app (start with **Watch a call**: it plays a full call in one click; **Try it live** needs Chrome and a microphone, 3 calls per visitor per day)
- **Deck:** [`docs/Roko-deck.pdf`](docs/Roko-deck.pdf)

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

- [x] Browser call in Hinglish, English and Marathi: microphone with turn detection, interruptions (barge-in), keypad entry, typed replies
- [x] Phone call through a Twilio number over Media Streams (8 kHz audio both ways, barge-in with `clear`); built and tested, the public number opens for the Round 3 finale
- [x] **Bank match: confirm, don't dictate.** Once amount, time and bank are known, the (simulated) bank finds the debit from the registered mobile, amount and time window, and the caller confirms it with one yes. If there is no match, Roko reads the UTR back in groups and accepts partial corrections ("nahi, aakhri 7 hai")
- [x] Officer console: complaint card whose fields turn red, amber, green or grey (missing, heard, confirmed, unverified), golden-hour timer, bank-match panel, scammer-list badge, filing status with acknowledgement number, transcript with English translation, decision log, take over, export case
- [x] Real-life failure handling: noise (asks again for that one detail only), wrong-length numbers (says what is wrong, offers the keypad, then marks unverified so filing never waits), OTP/PIN/CVV read-outs (stopped and removed before any log or model sees them), language switches mid-call, distress (slower voice), threats or a request for a human (immediate handoff), silence (5 s, 15 s, 30 s), 6-minute limit
- [x] Call recording and replay: every call leaves an event log (plus audio clips with keys) that the replay player runs; replays are static files, so they play even when the voice server sleeps
- [x] Simulated ticket system (NCRP/CFCFRMS-style), bank lookup, SMS gateway and scammer registry, all labelled "Simulated", behind the same contracts a real integration would use
- [x] Cost guard for the public link: 3 live calls per visitor per day, a $5 daily spend cap, past which the site offers replays, and hard caps per provider (Anthropic $2, Gemini $3, Google Cloud $5); past a cap Roko stops calling that provider and falls back down its chain
- [x] 83 tests and CI: the call flow end to end in three languages, spoken numbers (हज़ार, lakh, डेढ़, साढ़े), digits spoken in Hindi, Marathi and English, validators, the API over WebSockets, a whole phone call over the Twilio protocol with fake speech services; GitHub Actions also builds and boots the Docker stack with no `.env`

**Opens in Round 3:** an Indian number, WhatsApp, "Ask Roko before you pay" (catching a scam while it is happening), more languages, voice takeover by an officer, an evidence PDF, and real integrations with the 1930 ticket system and banks.

## How it works

```
 Caller ── phone (Twilio Media Streams, 8 kHz) ─┐
        └─ browser (mic, WAV turns over WS) ────┤
                                                ▼
                                  ┌──────────── API (FastAPI) ────────────┐
 every turn:  1 speech-to-text    │ Gemini 3.1 Flash-Lite → 2.5 Flash →    │
                                  │ Cloud Speech                           │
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
| Gemini 3.1 Flash-Lite / 2.5 Flash | speech-to-text, backup understanding | $0.50 per million audio tokens in (about ₹5.5 an hour of audio) | next model, then Cloud Speech-to-Text |
| Claude Haiku 5.5 | understanding, strict JSON | $0.10 in, $0.50 out per million tokens | Gemini, then the rule-based parser |
| Google Chirp 3 HD | Roko's voice | $30 per million characters; fixed lines are cached | WaveNet, then the browser's voice |
| Twilio | phone number and audio stream | $1.15 a month + $0.0125 a minute | browser calls and replays |
| Cloud Run, Vercel | voice server, web and replays | free tiers; about $4.50 to keep one instance warm while judging | replays are static and keep working |

A prototype phone call costs about ₹9 and a production call in India ₹2.4–6. At 1930's volume (32.4 million calls a year) that is ₹8–20 crore a year, under 0.1% of what was reported lost in 2025. Details in [docs/COSTS.md](docs/COSTS.md).

## Safety and privacy

- Roko never asks for an OTP, PIN or CVV; if a caller starts reading one out, Roko stops them, and the digits are removed before the transcript, the logs or any model sees them.
- Roko never calls anyone; updates come only by SMS, and every call ends with that warning, because "refund recovery" calls are the next scam.
- Consent is spoken and recorded before filing. Caller numbers are masked on every screen, log and replay; only the last four digits of an account are ever stored.
- Every decision is in the event log, and replays and simulated systems are labelled as such everywhere they appear.

See [docs/SAFETY.md](docs/SAFETY.md).

## Repo map

```
docker-compose.yml   proxy (Caddy :8080), web, api, govmock
.env.example         every key, left blank
api/                 FastAPI: channels, pipeline, understanding, flow, templates, recorder, tests
  app/flow.py          the call flow (state machine)
  app/nlu/             Haiku → Gemini → rules, and the code that validates their output
  app/speech/          Gemini STT, Google TTS, mu-law codec, turn detection
  app/session.py       one live call, any channel
  app/twilio.py        phone channel
  scripts/             seed replays, publish a recorded call as a replay
govmock/             simulated ticket system, bank lookup, SMS and scammer registry
web/                 Next.js: landing, watch a call, try it live, officer console
  public/replays/      replays served as static files
deploy/              Cloud Run build and deploy
docs/                design, costs, safety, deployment
```

## Tests

```bash
cd api && pip install -r requirements-dev.txt && python -m pytest -q
cd web && npm ci && npm run typecheck && npm run build
```

Built for the Wispr Flow "Build for Bharat" hackathon by Kartik Bulusu.

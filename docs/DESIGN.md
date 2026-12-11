# Roko design

Roko is the AI first responder for financial fraud: any victim, in any language, on any phone, gets a freeze request filed within minutes. This file explains how the prototype works and why it is built this way.

## Users

| User | What they need | What Roko gives them |
|---|---|---|
| Victim, or family calling for them | Get the money held and know what to do next | Answered at once in their language, a filed request within minutes, clear next steps, SMS updates |
| 1930 officer | Handle the volume and spend time on real cases | Supervises many calls, takes over with full context, gets a complete record |
| Bank fraud team | Act fast on accurate requests | A structured hold request with the transaction already identified |
| State cyber cell and I4C | See and stop patterns | Golden-hour metrics and repeat scammer IDs in real time |

## Decisions

**AI understands, code decides.** Models turn audio into text (Gemini) and text into strict JSON (Claude Haiku 5.5). They never choose the next step and never write what Roko says. A state machine decides; reply lines are written and reviewed per language; validators check every number. This makes calls predictable, testable and auditable, and lets the whole flow run without any model at all (no-key mode).

**Confirm, don't dictate.** Reading a 12-digit UTR aloud under stress fails often. Once the amount, time and bank are known, the victim's bank can find the debit from the registered mobile number, the amount and a time window, so Roko asks one question: "Is this the ₹48,000 payment to refund.help@ybl at 6:10?" One "haan" replaces twelve digits. UPI and IMPS payments settle instantly and are final, which is exactly why the hold must be requested fast. If the bank has no match, Roko falls back to reading the UTR back in groups of three and accepts partial corrections.

**Freeze first.** Roko files as soon as it has the minimum: amount, time and bank confirmed, plus one identifier (a matched transaction, a UTR, or the scammer's UPI ID or phone). Everything else can be added later by an officer. A number that fails its format check twice is saved as "unverified" for the officer; filing never waits on it.

**Record and replay.** Every call leaves an event log (and audio clips when voices are on). The same events drive the live phone view, the officer console and the replay player, so a recorded call replays exactly as it happened, from static files.

**Demo-first scope.** Everything visible in the video and the live link is real and runs from this repo. Systems Roko would integrate with (the NCRP/CFCFRMS ticket system, bank lookups, the SMS gateway, a shared scammer registry) are simulated behind realistic contracts and labelled "Simulated" wherever they appear.

## One turn

1. **Turn detection.** Phone: energy-based voice detection on 20 ms frames, 0.7 s of quiet ends a turn; louder, longer speech is needed while Roko talks, so echo is not taken as an interruption. Browser: the same idea on the microphone, sending one 16 kHz WAV per turn.
2. **Speech-to-text.** In the order STT_ORDER sets (default: Cloud Speech-to-Text, then Gemini 3.5 Flash-Lite, then Gemini 3.8 Flash), each with a timeout. The prompt asks for Devanagari for Hindi and Marathi, Latin for English words, and digits exactly as spoken.
3. **OTP check.** A rule looks for an OTP, PIN or CVV keyword next to 4–8 digits (written or spoken). If found, the digits are removed and nothing is sent to any model.
4. **Understanding.** Claude Haiku 5.5 via a forced tool call returns intent, fields, corrections and flags; Gemini is the backup; the rule-based parser is the last resort and the no-key mode.
5. **Validation.** Amounts must be in range; times in the last 30 days; banks must map to a known code; digits must actually appear in what the caller said; UPI IDs and phone numbers must match their formats. Anything that fails is dropped, never repaired.
6. **Call flow.** `api/app/flow.py` picks the next step and the line to say.
7. **Voice.** The line is synthesised with Chirp 3 HD (cached, so fixed lines play instantly after the first call), then streamed to the phone or browser.

## Call flow

`GREET → STORY → SAFETY → ASK ⇄ CONFIRM → CONSENT (→ FIX) → FILE → ACK → END`

| Situation | Detected by | What Roko does | Limit |
|---|---|---|---|
| Noise or unclear speech | Low confidence or empty text | "Aawaz kat rahi hai, phone mooh ke paas laaiye", asks again for that one detail | 2 tries, then keypad or move on |
| Number misheard | UTR 12 digits, phone 10 digits starting 6–9, UPI ID with @ | Says what is wrong ("Ye 11 ank hue, UTR 12 ka hota hai"), asks again, offers the keypad | 2 tries, then "unverified" |
| Correction ("nahi, aakhri 7 hai") | Intent "correction" | Fixes only that part and reads it back again | — |
| Mixed languages | Language per turn | Replies in it; keeps bank names and numbers as spoken | — |
| Silence | No speech for 5, 15, 30 s | "Main sun raha hoon", "Aap line par hain?", then saves the partial complaint, sends an SMS and ends | 30 s |
| Caller talks over Roko | Voice during playback | Stops speaking at once | — |
| Distress | Model score or keywords | Slower voice; reassures once; never promises the money back | — |
| OTP, PIN or CVV read out | Keyword plus digits | "Ruko! OTP kisi ko mat bataiye, mujhe bhi nahi.", removed from the transcript | — |
| Threat, extortion, or a request for a human | Model flag or keywords | Hands over to an officer with the full summary | Immediate |
| A provider is slow or down | Timeout | The next provider handles that turn | — |

## Data

`api/app/models.py` defines the one complaint schema every part shares. Each field is a slot with a value, a status (missing, heard, confirmed, unverified) and an attempt count. The flow's events (`say`, `caption`, `field`, `match`, `registry`, `ticket`, `sms`, `flag`, `decision`, `metric`, `state`, `call_ended`) are stored in SQLite and broadcast to the console; a replay is the same list with timestamps.

### Interfaces

```
POST /api/calls                     start a browser call (cost guard applies)
WS   /ws/call/{id}                  in: utterance | audio | dtmf | barge_in | playback_done | hangup
                                    out: the call's events (say events carry audio when voices are on)
WS   /ws/console                    snapshot of live calls, then every event
POST /twilio/voice                  TwiML <Connect><Stream> with a one-time token
WS   /twilio/stream                 8 kHz mu-law both ways; "clear" on barge-in; DTMF
GET  /api/health                    providers live, keys missing, spend today
GET  /api/calls, /api/calls/{id}, /api/calls/{id}/export, /api/calls/{id}/replay
POST /api/calls/{id}/takeover       officer takes the call

govmock (simulated)
POST /cfcfrms/tickets               -> {ack_no, status: "lien_requested"} after ~2 s
POST /bank/lookup                   {bank, msisdn, amount_inr, around} -> [transaction]
POST /sms/send, GET /sms/{msisdn}
GET  /registry/{identifier}         -> {reports_last_hour, first_seen}
POST /registry/report
```

## Deployment

The web app (landing, replays as static files, console UI) runs on Vercel; the voice server (API with the simulated systems in-process) on Cloud Run in Mumbai, because phone audio needs long-lived WebSockets. Locally, Docker Compose runs four services behind Caddy on port 8080. See `DEPLOY.md`.

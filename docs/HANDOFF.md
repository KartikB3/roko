# Handoff: where Roko stands (11 Dec 2026)

This file holds the context from the Windows Claude Code sessions (25 Nov to 11 Dec 2026), so work can continue on any machine. The rules for working in this repo are in [`../CLAUDE.md`](../CLAUDE.md).

## Timeline

| Date | What |
|---|---|
| 27–29 Nov | Round 2, the online build. Submitted on 30 Nov with the video, live link, repo and deck. |
| 2 Dec | Shortlist announced. **Roko is shortlisted.** |
| 4 Dec | All paid cloud resources shut down to stop costs (details below). Finals plan drafted. |
| **13 Dec** | **Finale on campus.** Shortlisted teams build and demo in person in front of Wispr leadership, AI founders and investors. The rules and scoring are not published yet: check the participant dashboard (hackos.scaler.com/wispr/dashboard.html) and the Discord. |

Prizes: ₹7 L, ₹5 L and ₹3 L for the top three by total score, and ₹1.25 L for 4th to 15th. There is also a Singapore trip and an interview at Wispr.

## What is live and what is gone

| Thing | State |
|---|---|
| Repo (github.com/KartikB3/roko, public) | Up to date. CI green. No keys anywhere in its history. |
| Web on Vercel (https://roko-five.vercel.app) | **Still up** (Hobby plan, which can't charge). Replays and the console work. "Try it live" fails because the API is gone. |
| Voice server on Cloud Run (`roko-voice`, asia-south1) | **Deleted on 4 Dec.** |
| Artifact Registry repo `roko` | **Deleted on 4 Dec.** The deploy script recreates it. |
| Google API keys (TTS + STT key, Gemini key) | **Deleted on 4 Dec.** They can be restored in the Cloud console until about 3 Jan 2027, or you can make new ones. |
| Anthropic | Prepaid credit, auto-reload off. The key still exists in the old machine's `.env`; revoke it or make a new one. |
| Gemini | Prepaid credit used up. The key is commented out in `.env`. |
| Twilio | Trial account, never upgraded. The trial blocks `<Stream>`, so there is no phone line yet. |
| Wispr Flow API | Integration built and tested (`api/app/speech/stt.py`, `_wispr`). It switches on when `WISPR_API_KEY` is set. **No key yet**, because access needs approval. |

## Bringing it back (about 15 minutes, needs the owner's OK because it touches accounts)

1. Copy `.env.example` to `.env` and fill it in:
   - `ANTHROPIC_API_KEY`.
   - `GOOGLE_TTS_API_KEY`: a new Google API key restricted to **Cloud Speech-to-Text** and **Cloud Text-to-Speech**. It powers both speech-to-text and Roko's voice.
   - `GEMINI_API_KEY`: optional, only if credit is added.
   - `WISPR_API_KEY`: if Wispr grants access.
   - `ALLOWED_ORIGINS=https://roko-five.vercel.app`
   - `CALLS_PER_VISITOR_PER_DAY=3`
   - Caps, already the defaults: `ANTHROPIC_CAP_USD=2`, `GEMINI_CAP_USD=3`, `GOOGLE_CLOUD_CAP_USD=5`.
2. Install gcloud and run `gcloud auth login`. The Google Cloud project is the one already used, an AI Studio "gen-lang-client" project; the owner knows the ID.
3. Run `PROJECT=<id> ./deploy/cloudrun.sh`. It builds, deploys and prints the URL. For judging day, add `MIN_INSTANCES=1` so the first call doesn't wait for a cold start (about $4.50 a day). Set it back to 0 afterwards.
4. In Vercel, under Settings, then Environment Variables, set `NEXT_PUBLIC_API_URL` to the new Cloud Run URL and **redeploy** it. The variable is baked in at build time.
5. Check: `curl <url>/api/health` should show `"mode": "full"`.
6. Set hard per-minute quotas on the two Google APIs in the console. The app's own caps reset on every cold start.

Local dev needs no keys: `docker compose up` and open http://localhost:8080. You can also run `uvicorn` in `api/` and `npm run dev` in `web/`.

## Decisions made so far (and why)

- **No paid phone line in Round 2.** Twilio needs about ₹2k of prepaid credit (the upgrade), and the owner didn't want to commit it before a shortlist. We went browser-only. The phone channel (`api/app/twilio.py`) is built and tested against the Twilio protocol, and is labelled "opens in Round 3". The finals budget is now **₹2–3k**, so the upgrade is affordable if the phone line is worth it.
- **Speech-to-text chain:** Wispr (if a key is set, 16 kHz audio only) → Gemini 3.1 Flash-Lite → 2.5 Flash → Google Cloud Speech-to-Text → the browser's Web Speech. The Round 2 demo ran on Cloud Speech-to-Text.
- **Understanding:** Claude Haiku 5.5 → Gemini → the rule-based parser. Voice: Chirp 3 HD → WaveNet → the browser.
- **Wispr branding:** a real integration with Google as the fallback, never a relabelled Google service. The README has a "Built with Wispr Flow" section. *The owner was to confirm that "prompts and docs were dictated with Wispr Flow" is true.*
- **Hard per-provider caps** (`api/app/budget.py`): once a cap is hit, that provider is skipped and the next one in its chain is used. There is also a $5 daily cap and 3 live calls per visitor per day.
- **Replays** are static JSON in `web/public/replays/`, so they work with no server.

## Finals plan

**Theme:** move from reporting fraud to **stopping it**. Round 2: "You lost money; tell Roko and it files a freeze request in minutes." Finals: "Roko listens *while* the scam is happening, warns you before you pay, and if it's too late, files the complaint with what it already heard."

Why this direction:
- Digital arrest scams are the fear story of 2026: about ₹647 crore was lost in January–August alone.
- In June 2026, the Home Minister ordered the 1930 helpline rebuilt with AI and more languages. Roko is a working answer to that order.
- It reuses almost all of the existing system.

### What to build, in priority order

1. **Roko Listen (the centrepiece, must have).** The victim puts the scam call on speaker, and Roko listens on a laptop or phone (the browser mic).
   - Speech-to-text turns go into code that spots warning signs, in Hindi, English and Marathi. Examples: "CBI", "customs", "parcel", "drugs", "arrest warrant", "stay on video", "don't tell family", "RBI safe account", "KYC expired", "share OTP", "transfer now". Haiku may *classify* the conversation as a second signal.
   - **Code** adds up a risk score and decides when to interrupt; the AI never decides.
   - Roko then speaks a reviewed template, loud and in the caller's language. For example: *"Ruko. Yeh scam hai. Police video call par arrest nahi karti. Phone kaato."* (Stop. This is a scam. Police don't arrest anyone over a video call. Hang up.)
   - It also sends a (simulated) SMS to a family member the victim has chosen.
   - Put it in the state machine as new states, not in model output.
2. **"Too late?" hand-off (must have).** If money already moved, Roko switches into the existing reporting flow. Amount, bank, scammer phone and UPI ID heard during the scam call are **already filled in**, so the caller only confirms them.
3. **Console: a "scam in progress" lane (should have).** Live interceptions appear next to complaints. Officers write case notes by dictating them with **Wispr Flow** (the desktop app types into any text field), which is real Wispr use on stage.
4. **Phone number via Twilio (nice to have).** Only if the owner approves the upgrade. An Indian number needs regulatory paperwork that may not clear in time, so a US number can serve for the stage demo, presented honestly. Stretch goal: the victim merges Roko into the scam call as a conference participant.
5. **One more language (nice to have).** Kannada (the campus is in Bengaluru) or Tamil. Chirp voices and Cloud speech-to-text already support both; the work is templates and number parsing.
6. **Keep one small, separate extension for the on-site build.** For example, a new scam type, or a WhatsApp voice note as an entry point. Then whatever the on-site brief asks for, we add to a demo that already works.

### If starting on 11 Dec (two days left)

- **11 Dec:**
  - Owner OKs new keys and a redeploy, and emails wispr.support@scaler.com for API access.
  - Build Roko Listen (warning-sign rules + risk score + interrupt template + states) with tests.
  - Build the "too late" hand-off with pre-filled fields.
- **12 Dec:**
  - Add the console lane and Wispr-dictated notes.
  - Record the exact stage flow as a replay to fall back on (hall noise, wifi).
  - Write a 3-minute demo script, add 2–3 deck slides and rehearse twice.
  - Freeze the code and redeploy with `MIN_INSTANCES=1`.
- **13 Dec:** build the on-site extension, then demo. Bring a wired headset or directional mic. Have the replay ready.

**The demo moment to plan back from:** a teammate plays a "CBI officer" on speaker, and Roko cuts in mid-threat. Then the version where the victim already paid plays, and the complaint files itself with the details pre-filled.

## Open items

- [ ] Get the Round 3 brief and scoring from the dashboard or Discord, and adjust scope to it.
- [ ] Ask for Wispr API access (wispr.support@scaler.com and Discord).
- [ ] Decide on the Twilio upgrade (about ₹1.7k).
- [ ] New Google key plus a redeploy (see "Bringing it back").
- [ ] README: the demo video link still reads "_link added at submission_"; the test count says 83 but there are 84.
- [ ] Confirm the "dictated with Wispr Flow" claim in the README and deck is true.
- [ ] After the finale: set Cloud Run back to `MIN_INSTANCES=0`, or delete it again; delete the keys if the project is over.

## Where things are in the code

- `api/app/flow.py`: the call state machine. New Listen states go here.
- `api/app/templates.py`: every line Roko says, per language.
- `api/app/nlu/`: Haiku → Gemini → rules, plus validation (`rules.py` is the no-key parser).
- `api/app/speech/stt.py` (Wispr, Gemini, Cloud Speech) and `tts.py` (Chirp, with a cache).
- `api/app/budget.py`: per-provider caps. `api/app/guard.py`: per-visitor limits and the daily cap.
- `api/app/session.py`: one live call on any channel. `api/app/twilio.py`: the phone channel.
- `web/app/live/page.tsx`: "Try it live". `web/app/console/`: the officer console. `web/lib/useLiveCall.ts`, `useReplay.ts`, `voice.ts`: call, replay and audio logic.
- `docs/deck.html` → `docs/Roko-deck.pdf`, printed with headless Chrome using `--print-to-pdf`.

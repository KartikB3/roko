# Roko finale runbook: from keys to Sunday

Updated Friday 11 December 2026, 13:30 IST. Finale: Sunday 13 December, Electronic City, Bengaluru.

This is the end-to-end checklist for getting Roko onto real phones. Each stage has the commands, what "pass" looks like, and what to do when it fails. Do the stages in order: don't start one until the one before it passes.

## Where things stand

| Stage | What | Status |
| --- | --- | --- |
| 0 | Code on `v2-calls-the-real-office` | ✅ CI green |
| 1 | Twilio account, US number, India-only Geo permissions | ✅ test call rang Kartik's phone |
| 2 | Keys in `.env`, checked | ✅ "Ready for Call me" (re-run once after `d24cf5a`, see Stage 2) |
| 2b | Optional: a real call from this laptop through a tunnel | not started |
| 3 | Voice server on Cloud Run | next |
| 4 | Website on Vercel | |
| 5 | First real Call me, office answered on the laptop | |
| 6 | Two phones: office, family joined, one-time code, voicemail | |
| 7 | Saturday: 5 real calls, `/proof` numbers, backup video, rehearsals | |
| Sun | Go/no-go at the venue | |

## The setup as decided

| Piece | Choice | Notes |
| --- | --- | --- |
| Phone line | Twilio, US local number **+1 984 333 5620**, account upgraded ($20, auto-recharge off) | Geo permissions: **India only**. Compliance, SHAKEN/STIR, CNAM, Branded Calling: skipped (US-only, don't affect calls to India) |
| Voice | Google Text-to-Speech, Chirp 3 HD | `GOOGLE_TTS_API_KEY`, project with the $300 credit; key restricted to Text-to-Speech + Speech-to-Text |
| Speech-to-text | Google Speech-to-Text first (exact in ~1.5 s), then Gemini 3.5 Flash-Lite | `STT_ORDER=wispr,cloud,gemini` (default). Wispr API: not available (organisations only) |
| Understanding | Gemini 3.5 Flash-Lite (~1 s), then the built-in rules | Gemini key on the **free tier**, in its own AI Studio project (the $300 credit doesn't cover the Gemini API). No Anthropic key; add one any time and Haiku takes over |
| One-time codes | Twilio Verify, service "Roko" made automatically | `TWILIO_VERIFY_SID` left empty |
| "Is this real?" checker | Rules in code (no keys), plus domain age (RDAP, no key) and Google Web Risk | Web Risk uses `GOOGLE_TTS_API_KEY`: **enable the Web Risk API** in that project and **add it to the key's API restrictions**. `check_keys.py` tests both lookups. `WEB_RISK=0` turns it off |
| Server | Cloud Run, `asia-south1`, 1 warm instance | Data lives in `/tmp`: a redeploy or restart clears cases and `/proof` counts |
| Website | Vercel, root `web/`, `NEXT_PUBLIC_API_URL` = the Cloud Run URL | |

### `.env` (repo root, git-ignored; never commit it, never paste keys anywhere)

| Setting | State |
| --- | --- |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_NUMBER=+19843335620` | set |
| `GOOGLE_TTS_API_KEY`, `GEMINI_API_KEY` | set |
| `ACCESS_SECRET`, `CONSOLE_PASSCODE`, `JUDGE_CODE`, `DAILY_SPEND_CAP_USD=15` | set |
| `WISPR_API_KEY`, `ANTHROPIC_API_KEY` | empty on purpose |
| `PUBLIC_BASE_URL` | empty: the deploy script sets it on Cloud Run (or the tunnel URL in Stage 2b) |
| `TWILIO_VERIFY_SID` | empty: made automatically |

### Money limits (all on by default)

- **Twilio:** every call carries a Twilio `TimeLimit` (Call me 7 min, office/family 4.5 min, call-back 1.5 min). Before dialling, the call's worst case ($0.06 a minute) is reserved against `TWILIO_DAILY_CAP_USD=5`. At most `TWILIO_CALLS_PER_DAY=40`. Nothing is dialled below a `TWILIO_BALANCE_FLOOR_USD=3` balance. Inbound calls are refused (unbilled). Follow-ups stop at 2 per case. One-time codes: 3 per number, 6 per network a day.
- **AI providers:** `DAILY_SPEND_CAP_USD=15` a day, and in total Gemini $3 and Google Cloud $5 before Roko falls back to the next provider.
- A full demo (Call me + office, 2–3 minutes each) costs about $0.30 on Twilio.

## Local setup (Mac)

```bash
git clone https://github.com/KartikB3/roko.git && cd roko   # or: cd roko && git pull
git checkout v2-calls-the-real-office
cd api
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q          # 174 passed
cd ../web && npm ci && npm run typecheck && npm run build
```

## Stage 2: keys (re-check)

```bash
cd api && .venv/bin/python scripts/check_keys.py
```

**Pass:** ends with **"Ready for Call me."** Also: the voice line says `Chirp3-HD-Charon`; Google Speech-to-Text says OK with "नमस्ते बिजली का बिल बाकी नहीं है"; the three **"Gemini reading …"** lines say OK, each under 3 s (these are the readers the demo uses). `Gemini speech (gemini-3.8-flash)` timing out is fine: it's the last fallback.

**If a Gemini reading line is slow or failing on every run:** add an Anthropic key ($5 credit; Roko stops at $2), or remove `GEMINI_API_KEY` so the rules answer instantly.

## Stage 2b (optional): a real call from this laptop, before deploying

Twilio must reach the server over the internet, so run a tunnel.

```bash
brew install cloudflared
# terminal 1
cloudflared tunnel --url http://localhost:8000          # prints https://<random>.trycloudflare.com
# terminal 2: the voice server, with .env loaded and the tunnel as its public address
cd api
set -a; source ../.env; set +a
export PUBLIC_BASE_URL=https://<random>.trycloudflare.com
.venv/bin/python -m uvicorn app.main:app --port 8000
# terminal 3: the website
cd web && NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

**Test:** open `http://localhost:3000/office` (enter the passcode) in one tab and `http://localhost:3000/help` in another. In `/help`, open the demo drawer, enter the judge code, type your mobile in **Call me**, leave the second phone empty, press Call me. Answer, read the SMS ("Bijli wale ka message aaya hai, MSEDCL ke naam se, aaj raat 9:30 baje connection kat jayega, officer ko 98765 12345 pe call karo"), give a consumer number and a name, say "haan" to the plan. On `/office` click Answer and tap or say "Koi bill baaki nahi". **Pass:** you hear "fraud" on your phone; `/help` shows the plan (scam number struck out), the office transcript and the verdict.

## Stage 3: voice server on Cloud Run (about 20 min)

```bash
brew install --cask google-cloud-sdk
gcloud auth login
cd roko                                         # repo root, on v2-calls-the-real-office
MIN_INSTANCES=1 PROJECT=<project-id> ./deploy/cloudrun.sh
```

The project ID is in the Cloud console's project picker (often `roko-finale-123456`). The first run enables Cloud Run, Cloud Build and Artifact Registry and builds the image (5–8 min). It copies every `.env` line except `NEXT_PUBLIC_*`, sets `PUBLIC_BASE_URL` to the service URL, and prints that URL.

**Test:**
```bash
cd api && .venv/bin/python scripts/check_keys.py --server <URL>
```
**Pass:** "server reachable", "Call me on", "console locked", "unsigned webhook got 403". Also open `<URL>/api/health`: `phone_budget` shows `cap: 5`.

**If the build fails with a permissions error** (new projects): grant the default build account its roles, then rerun the deploy:
```bash
PN=$(gcloud projects describe <project-id> --format='value(projectNumber)')
for r in roles/artifactregistry.writer roles/logging.logWriter roles/storage.objectViewer; do
  gcloud projects add-iam-policy-binding <project-id> --member="serviceAccount:$PN-compute@developer.gserviceaccount.com" --role=$r
done
```

**Changing a setting later:** edit `.env` and rerun the deploy, or `gcloud run services update roko-voice --region asia-south1 --project <project-id> --update-env-vars KEY=value`. Either restarts the server and clears its data: do it before Saturday's test calls.

## Stage 4: website on Vercel (about 15 min)

1. Vercel project → Settings → Environment Variables: `NEXT_PUBLIC_API_URL` = the Cloud Run URL, for **Production and Preview**.
2. Deploy the branch. Default: merge `v2-calls-the-real-office` into `main` once Stage 5 passes, so roko-five.vercel.app shows v2. Until then, use the branch's Vercel preview link.
3. Put the Vercel URL in `.env` as `ALLOWED_ORIGINS=https://roko-five.vercel.app` (plus the preview URL if used) and redeploy the server.

**Test:** on phone and laptop, open `/help` → demo drawer → "Fake electricity SMS". **Pass:** verdict "Fake", Roko speaks in the Google voice, no error banner. `/watch`, `/directory` (25 entries), `/proof`, `/pay` all load.

## Stage 5: first real Call me (15 min, run it twice)

Laptop: `/office`, passcode. Phone: `/help`, judge code, your mobile in Call me, second phone empty. Then the same conversation as Stage 2b.

**Pass, twice in a row:** Roko greets within ~3 s of answering; the plan shows the scam number struck out; you hear "fraud"; the whole call is under 2.5 min; `/proof` shows the phone call and an answered office call.

## Stage 6: two phones (20 min)

- **A, office on Phone B:** Call me with your mobile, Phone B in the second field; Phone B answers as MSEDCL. Pass: as Stage 5, no laptop.
- **B, family joined:** "CBI officer video call pe hai, digital arrest" → "haan abhi bhi call pe hai" → "meri behen ko bulao, <Phone B>" → a name → "haan". Phone B: "haan, main aa rahi hoon". Pass: Roko says it's joining her; both phones hear each other; Roko is silent.
- **C, hand-over** (only with `HANDOFF_NUMBER` set): "officer se baat karao". Pass: Phone C rings, hears an English summary, then is connected.
- **D, a visitor without the judge code:** private window, `/help`, your mobile, "Get code by call", enter the code, Call me. Pass: the code is read out first; Roko rings only after the right code; a wrong code is refused; no second-phone field.
- **E, voicemail** (only if your carrier has voicemail): Test B, but let Phone B ring out. Pass: no message left; Roko says your sister didn't answer.

## Stage 7: Saturday

- 5 calls with family or friends on their own phones (different voices, one noisy room, one in Marathi).
- `/proof` → "Count from" 11 Dec → numbers into the deck.
- Record the backup video. Three timed rehearsals of the 3-minute script (`docs/FEATURES.md`).
- **Pass:** at least 4 of 5 calls reach a verdict without a retry; median reply under 3 s; Twilio usage under $10; the third rehearsal fits in 3:00.
- **Don't redeploy after the test calls**: it resets `/proof`.

## Sunday go/no-go (30 min before the slot)

- `check_keys.py --server <URL>` ends "Ready for Call me".
- One warm instance; `/api/health` answers in under a second; Twilio balance above $10.
- One full Call me on venue Wi-Fi and one on the hotspot, office on Phone B.
- Tabs loaded: `/help` (judge code entered), `/watch`, `/proof`, the deck. Phone A on speaker near the mic. Backup video on the laptop.

| If this fails | Do this instead |
| --- | --- |
| A judge's phone doesn't ring | Call me to your own phone; Judge B still plays the office |
| Phone B doesn't ring | Answer the office on `/office` |
| Venue network blocks the call | Laptop on the hotspot; still failing: the browser scenario in `/help` |
| Server down or slow | `/watch` plays the recorded runs without the server |
| Everything | The backup video |

## Iteration 2 features: setup and Saturday tests

**WhatsApp (Twilio sandbox), 5 min**
1. Twilio Console → Messaging → Try it out → Send a WhatsApp message. Note the sandbox number and the `join <two words>` code.
2. Sandbox settings → "When a message comes in": `https://<cloud-run-url>/twilio/whatsapp`, method POST. Save.
3. From your phone, send the join code to the sandbox number on WhatsApp. Then forward any scam text, a screenshot, or a voice note.
4. Expected: a reply within ~5 s starting "🚩 SCAM" with reasons, plus a voice note in your language (needs `GOOGLE_TTS_API_KEY` and `PUBLIC_BASE_URL`).
Limits: `WHATSAPP_PER_HOUR=20` per sender, `WHATSAPP_PER_DAY=400`. Unsigned webhooks are refused. Public (non-sandbox) WhatsApp needs Meta business verification: roadmap.

**Shield, 10 min**
- Browser: open `/shield`, "Try it by typing", type a digital-arrest script. Then "Start listening" with a second phone on speaker playing the scammer.
- Phone: `/shield` → "Bring Roko into my call" with your number and the judge code. While a second phone is calling yours, answer Roko's call and tap **Merge**. Check your carrier allows merging (VoLTE conference); if not, use the browser way on stage.

**Family alert, 5 min**
- On `/help` or via `POST /api/family` with the judge code, save your second phone as family. Paste a scam into the checker: the second phone should ring within ~5 s with a short message.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `check_keys` test call: Twilio error 21215 | India not ticked in Voice → Settings → Geo permissions |
| 21219 | Account still on trial |
| 20003 | SID or token mistyped in `.env` |
| Call me says "Today's phone budget is used up" | The $5 daily Twilio cap; raise `TWILIO_DAILY_CAP_USD` and redeploy, or wait for tomorrow |
| "The phone line's balance is too low" | Twilio balance under $3 + the call's worst case |
| The call connects but Roko is silent | `PUBLIC_BASE_URL` wrong or not `https`; the server log shows no `/twilio/stream` connection |
| Roko hears nothing / always "please repeat" | Speech-to-text failing: rerun `check_keys.py`; the Google line must be OK |
| Replies take 4+ s | A provider is timing out before the fallback; check the Gemini lines; `STT_ORDER=cloud,gemini` keeps Google first |
| Judge's phone shows "spam" or nothing | Truecaller or international-call blocking; allow +1 984 333 5620 |
| Links in `/help` stop working after a restart | `ACCESS_SECRET` not set on the server |

## What hasn't been tested on real phones yet

Call me end to end; the office leg on a second phone; joining calls (family, office wants the person); hand-over with a whisper; one-time codes by call and SMS; voicemail detection; the call-back; Gemini reading live callers (only the key check so far); Marathi lines; an Android phone. Stages 2b, 5 and 6 cover them.

# Roko: notes for Claude Code

Roko is a voice AI for India that calls the real office for you ("Is this real?", unpaid wages, threats). Finale: Sunday 13 December 2026, Bengaluru. Owner: Kartik.

**Start here:** `docs/PROJECT.md` (the whole project explained), `docs/DEMO.md` (finale script and what to do when something breaks), `docs/QA.md` (judge questions with honest answers), `docs/HANDOFF.md` (state as of Sat 12 Dec 15:10, Kartik's to-do, open decisions, API contracts), then `docs/RUNBOOK.md` (stages, commands, pass criteria, current status). Also `docs/FEATURES.md` (what's built and the demo script), `docs/DEPLOY.md`, `docs/SAFETY.md`.

## Work rules

- Branch `v2-calls-the-real-office`. Don't push to `main` or open a PR unless Kartik says so.
- Never commit `.env`, never print, log or paste a key or token. `api/scripts/check_keys.py` masks everything; use it to check keys.
- Before any commit: `cd api && .venv/bin/python -m pytest -q` (475 pass) and `.venv/bin/python scripts/offscript.py` (23/23) and `cd web && npm run typecheck && npm run build`.
- `web/AGENTS.md`: this Next.js version differs from older ones; read `web/node_modules/next/dist/docs/` before changing web code.

## Don't loosen these without Kartik asking

- Roko never dials 112, 100, 101, 102, 108, 1930, 1098, 181, 1091 (`api/app/outcall/dialer.py` `NEVER`).
- No call without the person's yes to the plan; only checked directory numbers in live mode.
- The code check on every sentence Roko says on a call (`api/app/outcall/guard.py`).
- An OTP never leaves the server (rules handle it before any model).
- Twilio quotas in `api/app/phonebudget.py`: TimeLimit on every call, worst case reserved against the daily cap, call count, balance floor, inbound refused. Real calls cost money: iterate in the browser (`/help` demo drawer, `/office`), and place real calls only for a stage test.
- One-time code before Call me for anyone without the judge code (`api/app/verify.py`).
- Simulated parts stay labelled as simulated.

## Facts that bite

- Cloud Run keeps data in `/tmp`: any redeploy or env change clears cases and `/proof` counts.
- The Gemini API key is on the free tier (Google's $300 credit doesn't cover it). Gemini 2.5 models answer 404 for new projects; the defaults are `gemini-3.5-flash-lite` and `gemini-3.8-flash`.
- The Wispr Flow API is for approved organisations only; `WISPR_API_KEY` stays empty. The hackathon expects building *with* the Wispr Flow app, by voice.
- The Twilio number is US (+1 984 333 5620): calls show as international; it can't dial Indian short codes or toll-free numbers. Company landlines it can (SBI, HDFC, ICICI abroad lines, Flipkart are in the directory); `directory.first_number()` picks the dialable one.
- Kannada, Telugu and Marathi lines are machine-written: a native speaker should listen before the stage.
- The message checker never says "safe"; shared scam memory can only add an amber, never a red.

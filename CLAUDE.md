# CLAUDE.md: working on Roko

Roko is a voice AI first responder for financial fraud in India, built for the Scaler × Wispr Flow "Build for Bharat" hackathon. Round 2 was submitted on 30 Nov 2026 and **shortlisted**. The finale is **13 Dec 2026, on campus**: build and demo in person.

**Read `docs/HANDOFF.md` first.** It has the current state (what is live, what was deleted), how to redeploy, the finals plan and the open decisions.

## Rules (from the owner; do not break them)

- Never commit `.env` or any key. This repo is **public**. Keys live only in `.env` (gitignored) and in Cloud Run env vars.
- Ask before anything that spends money or changes an account: Twilio upgrade, new Google keys, deploys, deleting resources.
- Never put the Twilio phone number anywhere public.
- Keep "Simulated" labels on the simulated systems (govmock) and "scripted simulation" on scripted replays. No false claims: Wispr is a real, key-gated integration, and we say it is off until we have a key.
- **AI understands, code decides.** Models only turn speech into text and text into strict JSON. The state machine (`api/app/flow.py`) picks every step, and every spoken line comes from reviewed templates (`api/app/templates.py`). Never let a model choose a step or write a line.
- Keep the tests passing (`cd api && python -m pytest -q`; 84 tests) and keep `npm run typecheck && npm run build` green in `web/`.
- The owner is cost-sensitive. Prefer free tiers and hard caps, and avoid prepaid commitments unless they agree.

## How the owner likes to work

- Short, plain answers. Give a recommendation, not a survey of options.
- Do the work, verify it (tests, a screenshot, a curl to health) and then report. Say plainly when something failed or was skipped.

## Gotchas

- Claude Haiku 5.5 (`claude-haiku-5-5`) rejects a non-default `temperature`, and a forced `tool_choice` needs `"thinking": {"type": "disabled"}`. Both are already handled in `api/app/nlu/haiku.py`.
- Gemini bills thinking tokens, and `thoughtsTokenCount` is counted in the cost.
- The per-provider spend caps (`api/app/budget.py`) are stored in SQLite under `DATA_DIR=/tmp/roko` on Cloud Run, so they **reset on every cold start or redeploy**. Real backstops: Anthropic prepaid with auto-reload off, and Google API quotas.
- Vercel: the root directory is `web`, and `NEXT_PUBLIC_API_URL` is baked in at **build** time, so redeploy the web app after the API URL changes.
- Twilio trial accounts block `<Stream>`. The phone channel needs an upgraded account.
- Leftovers from the original Windows machine: write files with LF endings and use UTF-8 explicitly (`encoding="utf-8"`).

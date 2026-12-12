# Handoff: Saturday 12 Dec 2026, 15:10 IST

Read this first in a new session, then `CLAUDE.md` (rules) and `docs/RUNBOOK.md` (setup, stages, Saturday tests).

Finale: **Sunday 13 Dec, Scaler campus, Electronic City, Bengaluru**. Check-in 8:00 to 8:15 AM, Gate 6, team code 16157. The day: a 5-hour build sprint, then Round 1 (mentors, everyone), then Round 2 (jury, top 15).
- **Round 1 scoring:** build depth 50%, live reliability 20% (mentors use it off-script), voice-first flow 15%, user fit 15%.
- **Round 2 scoring:** problem and market, competitive edge and moat, technical depth, risks; 25% each.

## The pitch (decided today)

**"A chatbot can only talk. Roko acts, and a scam message can't talk it into anything."**

Roko is now a general **"Is this real?"** checker for every Indian, not just an electricity-bill story:
- **It acts:** it calls the organisation's real number, keeps chasing after the conversation, and rings your family.
- **Code decides, with a source for every rule:**
  - bank links must end in `.bank.in` (RBI);
  - banks call from 1600-series numbers (TRAI);
  - business SMS come from registered `-P/-S/-T/-G` sender headers (TRAI).
- **Many ways in:** voice, typed text, a screenshot, WhatsApp, or a live call (Shield).
- **Five languages:** Hindi, Marathi, English, Kannada and Telugu.

## State of the code

- Branch `v2-calls-the-real-office`, HEAD as of this file. **Not merged to `main`.** Main still has the old 16-slide deck.
- **Checks:**
  - `cd api && .venv/bin/python -m pytest -q`: **335 pass**
  - `cd api && .venv/bin/python scripts/offscript.py`: **23/23** off-script conversations finish (add `-v` for transcripts)
  - `cd web && npm run typecheck && npm run build`: passes
- CI is green on the last push.

### Built today (commit, what)

| Commit | What |
| --- | --- |
| `11ba1c0` | Off-script hardening. The office line "Koi bill baaki nahi" now reads as no. Roko answers "who are you / are you a bot". Examples instead of hanging up on mumbling. |
| `169f216` | **Kannada and Telugu** for everything the person hears (`api/app/help/lines_south.py`). Calls Roko places go out in English, with names spelled in Latin letters (`app/translit.py`). Fix: "no KYC pending" had been read as dues. |
| `c4142f1` `8b535aa` | **Message checker** `api/app/check/` (rules with sources, live domain age via RDAP, Google Web Risk, short-link expansion). `POST /api/check`. Wired into the voice flow. |
| `20a47a3` | Sanity corpus (`tests/test_check_corpus.py`): 26 scams caught, 25 genuine messages never called scams. Fix: real OTP SMS were being flagged. |
| `029fa25` | **Screenshot check** (Gemini copies the message into fixed fields and never judges it). |
| `ad622f8` | **Shared scam memory** (`check/memory.py`). Amber only, never a scam on its own. Hashed numbers. `GET /api/check/stats`. |
| `430c817` | **Family alert** (`check/family.py`). The family member confirms with a one-time code; a scam verdict rings them with a short message. |
| `fb704bc` | **Shield** (`api/app/shield/`, web `/shield`). Roko listens to a live call and warns everyone on a scam cue. Ways in: browser mic on speakerphone, typing, or phone merge (Call me with `shield=true`). |
| `2a589e9` | **WhatsApp** (`app/whatsapp.py`, `/twilio/whatsapp`). Forwarded text, screenshot or voice note in; verdict text plus a voice note out. Twilio sandbox. |
| `e67fc04` | Numbers a US line can actually ring, each read on the organisation's own site: SBI 080 2659 9990, HDFC +91 22 6160 6160, ICICI +91 22 3366 7777, Flipkart 044 4561 4700 (new entry). `directory.first_number()` picks the dialable one. |
| `4838135` `bf07e61` | **Phone-menu navigation** (`outcall/ivr.py`). On real calls to banks, shops and telecoms, Roko listens first, reads the menu, and presses keys via Twilio `<Play digits>` with a stream resume. It gives up honestly when only an account number gets through. |

Earlier today, Kartik's local Claude Code session pushed: one retry when the office doesn't answer (`e4be26e`), and the web redesign "paper, ink and a rubber stamp" with Call me first (`5b28c13`).

### Not yet tried on real phones (all tested with fakes)

- Shield phone merge
- WhatsApp sandbox
- Family alert call
- Phone-menu navigation on a real IVR
- Kannada and Telugu speech round trip (`check_keys.py` now tests it)
- Web Risk
- AMD and one-time codes

## Kartik's to-do (in order)

1. **Google Cloud:** enable the **Web Risk API** in the speech key's project and **add it to the key's API restrictions**. Then run `api/scripts/check_keys.py`. It now covers RDAP, Web Risk, and Kannada/Telugu voice and speech.
2. **Twilio WhatsApp sandbox:** set "When a message comes in" to `https://<cloud-run-url>/twilio/whatsapp` (POST), then send the join code from your phone. See RUNBOOK "Iteration 2 features".
3. **Redeploy Cloud Run.** This clears `/tmp`, so cases, `/proof` and scam memory start from zero; redeploy before Saturday's test calls.
4. **Saturday tests** (RUNBOOK):
   - family alert to your second phone (use the judge code)
   - Shield in the browser, then phone merge (check your carrier allows merging)
   - WhatsApp: text, screenshot and voice note
   - five real Call me runs
   - record a backup video
5. **Native speakers:** have someone listen to the Kannada, Telugu and Marathi lines before the stage. They are machine-written.
6. Bring headphones with a mic, government ID, the ticket, laptop and charger.

## Open decisions (ask Kartik)

- **One real test call to SBI 080 2659 9990** to check the phone-menu navigation on a real IVR. About $0.10. Needs `OUTCALL_MODE=live` for that call only. Asked; no answer yet.
- **Merge `v2-calls-the-real-office` into `main`?** Asked several times; no answer.
- **Which Stage 6 two-phone tests were run?** Unknown.
- **UI for the check card:** Kartik's local session was to build it. The API contract is below. If it isn't done, build a check card on `/` or `/help`.

## API contracts (for the UI)

- `POST /api/check {text, sender?, caller?, lang?, image?, mime?, visitor_id?, alert_family?}` returns:
  - `verdict`: scam / suspicious / no_red_flags / need_more (never "safe")
  - `red`, `amber`
  - `checks[] {id, label, status: fail|warn|pass|skip, detail, source, weight, data}`, fails first
  - `brand`, `found`, `links_followed`
  - `call {office_id, name, number, source}`
  - `say` (spoken summary in `lang`), `read_from_image`, `family_alert`
  - `400` empty or bad image · `503` screenshot reader off · `429` over 120 an hour per visitor
- `GET /api/check/stats` returns `today`, `week`, `by_source`, `top_scam_links`, `scam_numbers_week`, `note`.
- Family alert:
  - `POST /api/family/code {visitor_id, phone}` sends the code.
  - `POST /api/family {visitor_id, phone, relation, owner_name, lang, code}` saves; the judge code works as `code`.
  - `GET` and `DELETE /api/family?visitor_id=`
- Shield in the browser: `POST /api/calls {flow: "shield", name, language, mode}` then the usual `/ws/call`. Events: `shield`, `shield_cue {cue, red, detail, said}`, `shield_end {verdict, red, amber, complaint_text, where_to_report, family_alert}`.
- Shield by phone: `POST /api/callme {..., shield: true, name}`.
- Office calls emit `office_dtmf {key, why}` and `office_menu {state, detail}` (the web reducer handles both).

## New settings (all have defaults; see `.env.example`)

| Setting | Default | What it does |
| --- | --- | --- |
| `WEB_RISK` | `1` | `0` turns Web Risk off |
| `WEB_RISK_API_KEY` | the Google key | separate key for Web Risk |
| `WEB_RISK_PER_DAY` | 3000 | daily cap on Web Risk lookups |
| `CHECK_TIMEOUT_S` | 2.5 | time limit for each live lookup |
| `CHECKS_PER_HOUR` | 120 | checks per visitor per hour |
| `VISION_MODEL` | gemini-3.5-flash-lite | screenshot reader |
| `VISION_TIMEOUT_S` | 9 | screenshot read time limit |
| `MEMORY_MIN_PEOPLE` | 2 | distinct other people before a memory warning shows |
| `FAMILY_ALERTS_PER_DAY` | 3 | family alert calls per person per day |
| `WHATSAPP_PER_HOUR` | 20 | WhatsApp replies per sender per hour |
| `WHATSAPP_PER_DAY` | 400 | WhatsApp replies per day, server-wide |

## Risks to say out loud (Round 2) and to plan for

- **Gemini is on the free tier.** A room of mentors can hit its rate limit. The rules keep working; the screenshot reader and WhatsApp voice notes need Gemini (voice notes fall back to Google speech-to-text).
- **US Twilio number.**
  - Calls show as international.
  - It can't reach Indian toll-free numbers or short codes, so government helplines are out until we have an Indian number (Exotel or Plivo, a few days of KYC). That's the roadmap line.
  - Company abroad and landline numbers work.
- **WhatsApp is sandbox only.** Public use needs Meta business verification.
- **Cloud Run `/tmp` data** resets on every redeploy.
- **Phone merge needs carrier conference calling.** The browser Shield is the stage-safe fallback.
- **Bank agents won't discuss an account with an AI.** Roko then connects the person, or tells them to call themselves.

## Suggested next steps for the new session

1. Help Kartik through his to-do list. Debug anything the Saturday tests turn up.
2. Make sure a check card UI exists (paste box, Sender field, screenshot upload, rows, the stamp, speak `say`). Show `/api/check/stats` on `/proof`.
3. Refresh the Round 2 deck for the new pitch: problem and market, why not a chatbot, moat (sourced rules, the scam memory network, languages, acting not talking), technical depth, risks.
4. If approved, run the real SBI menu test and keep the recording as proof.
5. Plan the Sunday 5-hour sprint, built by voice with the Wispr Flow app. The hackathon theme is building by talking. Candidates: more brands and verified numbers, QR/UPI check, Shield polish.

# Deploying

## Check the keys first

Before deploying, check every key with one small real request each (prints OK or FAIL, never a key):

```bash
cd api && pip install -r requirements.txt
python scripts/check_keys.py                              # keys in ../.env
python scripts/check_keys.py --call 98xxxxxxxx            # + a short Twilio test call to your phone (about Rs 2)
python scripts/check_keys.py --server https://<voice-server>   # + the deployed server
```

## Voice server on Cloud Run (Mumbai)

Needs the gcloud CLI and a Google Cloud project with billing.

```bash
cp .env.example .env            # fill in the keys you have
PROJECT=your-project-id ./deploy/cloudrun.sh
# during judging, keep one instance warm:
MIN_INSTANCES=1 PROJECT=your-project-id ./deploy/cloudrun.sh
```

The script builds `api/Dockerfile` with Cloud Build, deploys with a 60-minute request timeout and session affinity (phone audio uses long WebSockets), sets `PUBLIC_BASE_URL` to the service URL, and prints the Twilio webhook and the Vercel setting. The simulated systems run in-process.

Set `ALLOWED_ORIGINS` in `.env` to your Vercel URL before deploying for production.

## Phone number (Twilio)

Roko only calls out on Sunday: "Call me" rings the judge, then Roko rings the office or family. Inbound calls to the US number work too, but Indian callers would pay international rates.

1. **Account and number.** Sign up, verify your own mobile, and buy a US local number with Voice (about $1.15 a month; the trial credit covers it).
2. **India on.** Voice → Settings → Geo permissions: tick India. Without this every call to +91 fails.
3. **Upgrade before Friday's test calls.** Trial accounts only call verified numbers and play a Twilio notice that needs a keypress. Add $20 once (card or PayPal); turn auto-recharge off. A debit card must allow international online payments.
4. **Inbound webhook (optional).** Phone Numbers → your number → Voice → "A call comes in": Webhook, `POST https://<voice-server>/twilio/voice`.
5. **Server settings** (Cloud Run variables or `.env`, never in code or chat):

   | Setting | Value |
   |---|---|
   | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_NUMBER` | from the Twilio console; the number as `+1…` |
   | `GOOGLE_TTS_API_KEY` | Roko's voice on phone calls (needed for "Call me") |
   | `JUDGE_CODE` | a word you tell the judges; "Call me" needs it |
   | `CONSOLE_PASSCODE` | locks the console, case pages and the office switchboard |
   | `ACCESS_SECRET` | a long random string (`openssl rand -hex 24`). Signs case, call and office links; without it every restart or second instance breaks open links |
   | `DAILY_SPEND_CAP_USD` | Speech, understanding and voice providers (not Twilio): **15** for the weekend |
   | `TWILIO_DAILY_CAP_USD` | Twilio, per day: default **5** is enough (a full demo costs about $0.30) |
   | `HANDOFF_NUMBER` | optional: the phone that rings when a caller asks for a person, or on a console take-over. It hears a short summary first. Without it Roko says nobody is on duty, and never "connecting you" |
   | `OFFICE_TEST_NUMBER`, `FAMILY_TEST_NUMBER` | optional: a phone that always plays the office or the family. The "Call me" form's second phone overrides it per call |

   With the auth token set, webhooks with a bad signature are rejected, and an audio stream only starts with the one-time token Roko issued for that call.
6. **Who can get a call.** With the judge code, Call me rings straight away and allows a second phone. Without it, the visitor first gets a one-time code on that phone from Twilio Verify (a voice call by default, SMS as the other choice), and gets no second phone. Codes are limited to 3 per number and 6 per network a day. Roko finds or makes a Verify service named "Roko"; set `TWILIO_VERIFY_SID` to use another.
7. **Voicemail.** Calls to an employer or a family member use Twilio's answering-machine detection. If a voicemail picks up, Roko leaves no message, hangs up and tells the person nobody answered. Calls to offices don't use it, because their phone menus would be mistaken for machines.
8. **Joined calls.** When both calls are on real phones, a family member who says yes, or an office that will only speak to the person, is joined to the person's call in a Twilio conference, and Roko steps out. Browser calls are never joined; Roko gives the usual answer instead.
9. **First real call.** Open `/help`, enter the judge code in the demo drawer, type your mobile in "Call me on my phone", leave the second phone empty, and answer the office on `/office` from a laptop. Then try with a second phone as the office.

**Fixed quotas.** Nothing can run up the Twilio bill. Four locks, each enough on its own:

| Lock | Default | What it stops |
| --- | --- | --- |
| Twilio time limit on every call | Call me 7 min, office/family 4.5 min, call-back 1.5 min | A call that never ends, even if the server crashes or two joined people keep talking. Twilio itself hangs up |
| Daily money cap, worst case reserved before dialling | `TWILIO_DAILY_CAP_USD=5` | A call that could take the day past the cap is never placed. Real cost replaces the reservation when Twilio reports the call's length |
| Calls per day | `TWILIO_CALLS_PER_DAY=40` | Loops and floods; one-time codes count too |
| Balance floor | `TWILIO_BALANCE_FLOOR_USD=3` | Read from Twilio before each call, so it holds even after a server restart clears the server's own counts |

Also: inbound calls to the Twilio number are refused unless `INBOUND_CALLS=1` (a refused call isn't billed); follow-up calls to an employer stop after 2 per case; one-time codes are limited to 3 per number and 6 per network a day; auto-recharge stays off, so the Twilio balance is the last cap. With $20 in the account and the defaults, at least $5 is left after three full days at the cap.

What it costs: about ₹4.5 a minute per leg to an Indian mobile ($0.0496 + $0.004 for the audio stream). One "Is this real?" demo is two legs of about 2 minutes: roughly ₹18–20.

What the judges will see: the call shows as an international call from a US number. Say so in the pitch; in India this moves to an Indian number (Exotel) after KYC.

## Web app on Vercel

1. Import the GitHub repo in Vercel and set **Root Directory** to `web`.
2. Environment variables: `NEXT_PUBLIC_API_URL=https://<voice-server>` and, once uploaded, `NEXT_PUBLIC_VIDEO_URL=https://www.youtube.com/embed/<id>`.
3. Deploy. Replays are static files under `web/public/replays`, so **Watch a call** works even when the voice server is asleep.

## Publishing a recorded call as a replay

```bash
python api/scripts/export_replay.py <call_id> --api https://<voice-server> \
  --slug real-hinglish --title "Hinglish: ₹48,000 UPI fraud, bank-matched and filed" --featured
git add web/public/replays && git commit -m "Add recorded call" && git push
```

Find call IDs on the console or at `GET /api/calls`.

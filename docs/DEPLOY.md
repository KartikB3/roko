# Deploying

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

1. Buy a US local number (Voice).
2. Phone Numbers → your number → Voice → "A call comes in": Webhook, `POST https://<voice-server>/twilio/voice`.
3. Put `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `TWILIO_NUMBER` in `.env` and redeploy. With the auth token set, webhooks with a bad signature are rejected, and the audio stream only accepts the one-time token issued by the webhook.
4. Trial accounts can only call verified numbers and play a notice first; upgrade before recording.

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

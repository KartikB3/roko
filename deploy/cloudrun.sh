#!/usr/bin/env bash
# Deploy the voice server (API + simulated systems in-process) to Cloud Run in Mumbai.
#   PROJECT=my-gcp-project ./deploy/cloudrun.sh            # reads keys from .env
#   MIN_INSTANCES=1 PROJECT=... ./deploy/cloudrun.sh       # keep one warm for judging
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT=${PROJECT:?set PROJECT to your Google Cloud project id}
REGION=${REGION:-asia-south1}
SERVICE=${SERVICE:-roko-voice}
TAG=$(git rev-parse --short HEAD 2>/dev/null || date +%s)
IMAGE="$REGION-docker.pkg.dev/$PROJECT/roko/api:$TAG"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project "$PROJECT"
gcloud artifacts repositories describe roko --location "$REGION" --project "$PROJECT" >/dev/null 2>&1 \
  || gcloud artifacts repositories create roko --repository-format docker --location "$REGION" --project "$PROJECT"
gcloud builds submit --project "$PROJECT" --config deploy/cloudbuild.yaml --substitutions "_IMAGE=$IMAGE" .

# .env -> a YAML env file for Cloud Run (blank values skipped; nothing is printed)
ENVFILE=$(mktemp)
trap 'rm -f "$ENVFILE"' EXIT
if [ -f .env ]; then
  tr -d '\r' < .env | grep -E '^[A-Z_]+=.+' | grep -v '^NEXT_PUBLIC_' | while IFS='=' read -r k v; do
    printf '%s: "%s"\n' "$k" "${v//\"/\\\"}"
  done > "$ENVFILE"
fi
echo 'DATA_DIR: "/tmp/roko"' >> "$ENVFILE"

gcloud run deploy "$SERVICE" --project "$PROJECT" --region "$REGION" --image "$IMAGE" \
  --allow-unauthenticated --port 8080 --timeout 3600 --session-affinity \
  --cpu 1 --memory 1Gi --min-instances "${MIN_INSTANCES:-0}" --max-instances "${MAX_INSTANCES:-1}" \
  $([ "${CPU_ALWAYS:-0}" = 1 ] && echo --no-cpu-throttling || echo --cpu-throttling) \
  --env-vars-file "$ENVFILE"

URL=$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format 'value(status.url)')
if ! grep -q "^PUBLIC_BASE_URL=.\+" .env 2>/dev/null; then
  gcloud run services update "$SERVICE" --project "$PROJECT" --region "$REGION" --update-env-vars "PUBLIC_BASE_URL=$URL" >/dev/null
fi
echo
echo "Voice server: $URL"
echo "  health:          $URL/api/health"
echo "  Twilio webhook:  POST $URL/twilio/voice   (Phone Numbers > your number > Voice > A call comes in)"
echo "  Vercel env:      NEXT_PUBLIC_API_URL=$URL"

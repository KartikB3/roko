import os
import tempfile

os.environ.setdefault("GOVMOCK_DELAY_S", "0")
for k in ("WISPR_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_TTS_API_KEY", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"):
    os.environ.pop(k, None)
# A fresh folder each run: daily limits and counts kept in the database must not leak
# from one test run into the next.
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="roko-test-"))

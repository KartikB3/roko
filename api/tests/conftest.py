import os

os.environ.setdefault("GOVMOCK_DELAY_S", "0")
for k in ("WISPR_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_TTS_API_KEY", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"):
    os.environ.pop(k, None)
os.environ.setdefault("DATA_DIR", "/tmp/roko-test-data")

"""Settings, read once from the environment. Every key is optional: without keys Roko
runs in no-key mode (rule-based understanding, the browser's own speech, replays)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _float(name: str, default: float) -> float:
    try:
        return float(_env(name, str(default)))
    except ValueError:
        return default


@dataclass
class Settings:
    wispr_api_key: str = field(default_factory=lambda: _env("WISPR_API_KEY"))
    gemini_api_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY"))
    anthropic_api_key: str = field(default_factory=lambda: _env("ANTHROPIC_API_KEY"))
    google_tts_api_key: str = field(default_factory=lambda: _env("GOOGLE_TTS_API_KEY"))
    twilio_account_sid: str = field(default_factory=lambda: _env("TWILIO_ACCOUNT_SID"))
    twilio_auth_token: str = field(default_factory=lambda: _env("TWILIO_AUTH_TOKEN"))
    twilio_number: str = field(default_factory=lambda: _env("TWILIO_NUMBER"))
    # Optional: a Verify service for "Call me" codes. Unset, Roko finds or makes one named "Roko".
    twilio_verify_sid: str = field(default_factory=lambda: _env("TWILIO_VERIFY_SID"))
    public_base_url: str = field(default_factory=lambda: _env("PUBLIC_BASE_URL").rstrip("/"))
    govmock_url: str = field(default_factory=lambda: _env("GOVMOCK_URL"))
    data_dir: Path = field(default_factory=lambda: Path(_env("DATA_DIR", "./data")))
    allowed_origins: str = field(default_factory=lambda: _env("ALLOWED_ORIGINS", "*"))

    # Gemini 2.5 models answer 404 for new projects; 3.5 Flash-Lite and 3.8 Flash are the current ones.
    stt_model: str = field(default_factory=lambda: _env("STT_MODEL", "gemini-3.5-flash-lite"))
    stt_fallback_model: str = field(default_factory=lambda: _env("STT_FALLBACK_MODEL", "gemini-3.8-flash"))
    nlu_model: str = field(default_factory=lambda: _env("NLU_MODEL", "claude-haiku-5-5"))
    nlu_fallback_model: str = field(default_factory=lambda: _env("NLU_FALLBACK_MODEL", "gemini-3.5-flash-lite"))
    tts_voice: str = field(default_factory=lambda: _env("TTS_VOICE", "Chirp3-HD-Charon"))
    tts_fallback_voice: str = field(default_factory=lambda: _env("TTS_FALLBACK_VOICE", "Wavenet-B"))

    # Speech-to-text order, first to last: any of wispr, gemini, cloud (Google Speech-to-Text).
    stt_order: str = field(default_factory=lambda: _env("STT_ORDER", "wispr,cloud,gemini"))
    stt_rehear: bool = field(default_factory=lambda: _env("STT_REHEAR", "") == "1")   # Gemini audio hangs on our key (13 Dec)
    stt_timeout_s: float = field(default_factory=lambda: _float("STT_TIMEOUT_S", 4.0))
    # "Is this real?" checks: live lookups give up after this long and say they couldn't check.
    check_timeout_s: float = field(default_factory=lambda: _float("CHECK_TIMEOUT_S", 2.5))
    # Google Web Risk (phishing/malware list). Uses the Google key unless WEB_RISK_API_KEY is set;
    # the Web Risk API must be enabled on that key's project. WEB_RISK=0 turns it off.
    web_risk_api_key: str = field(default_factory=lambda: "" if _env("WEB_RISK", "1") == "0"
                                  else (_env("WEB_RISK_API_KEY") or _env("GOOGLE_TTS_API_KEY")))
    web_risk_per_day: int = field(default_factory=lambda: int(_float("WEB_RISK_PER_DAY", 3000)))
    checks_per_hour: int = field(default_factory=lambda: int(_float("CHECKS_PER_HOUR", 120)))
    # Screenshots are read (copied into fields, never judged) by this Gemini model.
    family_alerts_per_day: int = field(default_factory=lambda: int(_float("FAMILY_ALERTS_PER_DAY", 3)))
    whatsapp_per_hour: int = field(default_factory=lambda: int(_float("WHATSAPP_PER_HOUR", 20)))
    whatsapp_per_day: int = field(default_factory=lambda: int(_float("WHATSAPP_PER_DAY", 400)))
    memory_min_people: int = field(default_factory=lambda: int(_float("MEMORY_MIN_PEOPLE", 2)))
    vision_model: str = field(default_factory=lambda: _env("VISION_MODEL", "gemini-3.5-flash-lite"))
    vision_timeout_s: float = field(default_factory=lambda: _float("VISION_TIMEOUT_S", 9.0))
    nlu_timeout_s: float = field(default_factory=lambda: _float("NLU_TIMEOUT_S", 3.0))
    tts_timeout_s: float = field(default_factory=lambda: _float("TTS_TIMEOUT_S", 4.0))

    daily_spend_cap_usd: float = field(default_factory=lambda: _float("DAILY_SPEND_CAP_USD", 5.0))
    # Hard caps per provider, in total (see budget.py). Past one, Roko stops calling that provider.
    anthropic_cap_usd: float = field(default_factory=lambda: _float("ANTHROPIC_CAP_USD", 2.0))
    gemini_cap_usd: float = field(default_factory=lambda: _float("GEMINI_CAP_USD", 3.0))
    google_cloud_cap_usd: float = field(default_factory=lambda: _float("GOOGLE_CLOUD_CAP_USD", 5.0))
    calls_per_visitor_per_day: int = field(default_factory=lambda: int(_float("CALLS_PER_VISITOR_PER_DAY", 3)))
    # One venue Wi-Fi is one IP for every judge, so the IP limit is far looser than the per-browser one.
    calls_per_ip_per_day: int = field(default_factory=lambda: int(_float("CALLS_PER_IP_PER_DAY", 40)))
    max_call_seconds: int = field(default_factory=lambda: int(_float("MAX_CALL_SECONDS", 360)))
    # Caller audio is kept only when asked for: it can hold a person's voice and story.
    record_audio: bool = field(default_factory=lambda: _env("RECORD_AUDIO", "0") in ("1", "true", "yes"))

    # Who may watch calls, take over, read records and play the office side. Unset: open (local dev only).
    console_passcode: str = field(default_factory=lambda: _env("CONSOLE_PASSCODE"))
    # A code handed to judges: lifts the per-visitor call limit (the spend cap still holds).
    judge_code: str = field(default_factory=lambda: _env("JUDGE_CODE"))
    # Signs per-call links (a caller's own export, an office's join link). Random per boot if unset.
    access_secret: str = field(default_factory=lambda: _env("ACCESS_SECRET") or os.urandom(16).hex())

    # Calling offices for a person. demo: every office call rings the browser office page, or
    # OFFICE_TEST_NUMBER if set (a phone in the room). live: only checked numbers from the directory.
    outcall_mode: str = field(default_factory=lambda: _env("OUTCALL_MODE", "demo"))
    office_test_number: str = field(default_factory=lambda: _env("OFFICE_TEST_NUMBER"))
    # A family member's phone for the threat demo; in live mode the person gives the number on the call.
    family_test_number: str = field(default_factory=lambda: _env("FAMILY_TEST_NUMBER"))
    # Twilio quotas (app/phonebudget.py): money per day (worst case reserved before each call),
    # calls per day, and a floor under the Twilio balance. Inbound calls are refused unless on.
    twilio_daily_cap_usd: float = field(default_factory=lambda: _float("TWILIO_DAILY_CAP_USD", 5))
    twilio_calls_per_day: int = field(default_factory=lambda: int(_float("TWILIO_CALLS_PER_DAY", 40)))
    twilio_balance_floor_usd: float = field(default_factory=lambda: _float("TWILIO_BALANCE_FLOOR_USD", 3))
    twilio_balance_required: bool = field(default_factory=lambda: _env("TWILIO_BALANCE_REQUIRED") == "1")
    inbound_calls: bool = field(default_factory=lambda: _env("INBOUND_CALLS") == "1")
    # A missed call to a second Twilio number (webhook /twilio/missed) is refused unanswered, so nobody
    # is billed, and Roko rings the caller back: +91 mobiles only, once a number a day.
    missed_calls: bool = field(default_factory=lambda: _env("MISSED_CALLS") == "1")
    missed_delay_s: float = field(default_factory=lambda: _float("MISSED_DELAY_S", 8.0))
    missed_per_day: int = field(default_factory=lambda: int(_float("MISSED_PER_DAY", 1)))
    # Stage safety: calls that didn't start from Call me (a missed-call ring-back, a call into Roko's number)
    # send every office and family call to this phone, where a team member plays the bank or the relative.
    # Never a real bank. Empty: those calls follow the usual rules (checked directory, live mode).
    stage_office_phone: str = field(default_factory=lambda: _env("STAGE_OFFICE_PHONE"))
    # A person's phone for hand-overs ("officer se baat karao", console take-over). Phone calls only.
    handoff_number: str = field(default_factory=lambda: _env("HANDOFF_NUMBER"))
    # Which flow a phone caller gets: "help" (Roko checks with the office for you; money already
    # gone hands over to the report flow) or "report" (straight to the complaint).
    phone_flow: str = field(default_factory=lambda: _env("PHONE_FLOW", "help"))
    calls_per_number_per_day: int = field(default_factory=lambda: int(_float("CALLS_PER_NUMBER_PER_DAY", 3)))
    office_call_seconds: int = field(default_factory=lambda: int(_float("OFFICE_CALL_SECONDS", 240)))
    # "Is this real?": when the office doesn't pick up and the person agrees, Roko tries once
    # more after this long, then calls them back with the answer.
    office_retry_after_s: float = field(default_factory=lambda: _float("OFFICE_RETRY_AFTER_S", 600))
    # "Money already gone": call (Roko rings the bank's official line and joins the person in) or
    # practice (the older report flow against a simulated bank, labelled as simulated).
    money_gone_flow: str = field(default_factory=lambda: _env("MONEY_GONE_FLOW", "call"))

    # A provider counts as available only while it is under its spending cap.
    @property
    def has_stt(self) -> bool:
        from .budget import ok
        # Gemini first; Cloud Speech-to-Text on the Google key also serves on its own.
        return (bool(self.wispr_api_key) or bool(self.gemini_api_key and ok("gemini"))
                or bool(self.google_tts_api_key and ok("google")))

    @property
    def has_nlu(self) -> bool:
        from .budget import ok
        return bool(self.anthropic_api_key and ok("anthropic")) or bool(self.gemini_api_key and ok("gemini"))

    @property
    def has_tts(self) -> bool:
        from .budget import ok
        return bool(self.google_tts_api_key) and ok("google")

    @property
    def has_twilio(self) -> bool:
        return bool(self.twilio_account_sid and self.twilio_auth_token and self.public_base_url)

    def missing_keys(self) -> list[str]:
        out = []
        for name, val in [("GEMINI_API_KEY", self.gemini_api_key), ("ANTHROPIC_API_KEY", self.anthropic_api_key),
                          ("GOOGLE_TTS_API_KEY", self.google_tts_api_key), ("TWILIO_ACCOUNT_SID", self.twilio_account_sid),
                          ("TWILIO_AUTH_TOKEN", self.twilio_auth_token), ("PUBLIC_BASE_URL", self.public_base_url)]:
            if not val:
                out.append(name)
        return out


settings = Settings()

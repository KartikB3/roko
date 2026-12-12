"""Where a call Roko places actually goes.

demo mode (default, OUTCALL_MODE=demo):
  - with Twilio set up and OFFICE_TEST_NUMBER (or FAMILY_TEST_NUMBER for the threat case)
    set, it rings that phone: a judge's phone plays the office;
  - otherwise it rings the demo office page in a browser (/office), where anyone with the
    join link plays the office.
live mode (OUTCALL_MODE=live), for a trusted session only (help/cases.py calls_live;
anyone else, and every scripted demo, gets the demo behaviour above):
  - an office is dialled only if it is a checked directory entry Roko may dial;
  - an employer or family member only on the number the person gave on this call;
  - never 112, 1930 or any emergency line; at most CALLS_PER_NUMBER_PER_DAY calls a number.
Short codes (1912) and Indian toll-free numbers need an Indian carrier, so with a non-Indian
Twilio number live mode refuses them rather than fail silently.
"""
from __future__ import annotations

import logging
import re
import secrets
from typing import Awaitable, Callable, Optional
from xml.sax.saxutils import escape

from .. import directory, phonebudget
from ..config import settings
from ..help import cases as C
from ..http import client
from .office import OfficeCall

log = logging.getLogger("roko.dialer")

NEVER = {"112", "100", "101", "102", "108", "1930", "1098", "181", "1091"}


def _digits(n: str) -> str:
    return re.sub(r"\D", "", n or "")


def demo_target(purpose: str, case: Optional[C.Case] = None) -> Optional[str]:
    if not settings.has_twilio or not settings.has_tts:
        return None
    if case and case.details.get("office_browser"):
        return None                       # the person chose to play the office on the /office page
    # "Call me" with a second phone: that phone plays the office (or the family member).
    if case and case.details.get("demo_office_phone"):
        return case.details["demo_office_phone"]
    if purpose == "family" and settings.family_test_number:
        return settings.family_test_number
    return settings.office_test_number or None


def live_target(plan: C.Plan) -> tuple[Optional[str], Optional[str]]:
    """(E.164 number, None) or (None, reason it may not be dialled)."""
    if plan.office_id:
        entry = directory.get(plan.office_id)
        if not entry or not directory.dialable(entry):
            return None, "not_dialable"
        for num in entry["numbers"]:
            if num["type"] in ("mobile", "landline") and num["dial"].startswith("+"):
                return num["dial"], None
        return None, "needs_indian_carrier"
    d = _digits(plan.dial or "")
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) != 10 or d[0] not in "6789":
        return None, "bad_number"
    return "+91" + d, None


async def place(case: C.Case, plan: C.Plan, *, on_event, on_done) -> tuple[Optional[OfficeCall], Optional[str]]:
    """Start the call. Returns the call, or None and why it was not placed."""
    for n in [plan.dial or "", plan.number_display]:
        if _digits(n) in NEVER:
            return None, "emergency_line"
    if C.calls_live(case, office=bool(plan.office_id)):
        target, why = live_target(plan)
        if not target:
            return None, why
        if not (settings.has_twilio and settings.has_tts):
            return None, "no_phone_line"
    else:
        target = demo_target(plan.purpose, case)
    day = case.now().strftime("%Y-%m-%d")
    key = target or f"browser:{plan.office_id or plan.number_display}"
    if target and C.count_outcall(key, day) >= settings.calls_per_number_per_day:
        return None, "daily_limit"
    oc = OfficeCall(case, plan, on_event=on_event, on_done=on_done)
    if target:
        try:
            await phonebudget.reserve("office", oc.id)
        except phonebudget.OverBudget as e:
            oc.ended = True
            return None, e.reason
        try:
            await twilio_call(oc, target)
        except Exception as e:
            log.warning("could not place the call: %s", repr(e)[:200])
            phonebudget.release(oc.id)
            oc.ended = True
            return None, "dial_failed"
        C.add_outcall(key, day)
        await oc.ring("phone")
    else:
        await oc.ring("browser")
    case.log(f"Calling {plan.office_name} ({'phone' if target else 'demo office page'})")
    C.save(case)
    return oc, None


AMD_PURPOSES = {"wages", "family"}


async def twilio_call(oc: OfficeCall, to: str) -> None:
    base = settings.public_base_url
    stream = base.replace("https://", "wss://").replace("http://", "ws://") + "/twilio/office-stream"
    twiml = (f'<Response><Connect><Stream url="{escape(stream)}">'
             f'<Parameter name="oc" value="{oc.id}"/><Parameter name="token" value="{oc.token()}"/>'
             f'</Stream></Connect></Response>')
    data = {"To": to, "From": settings.twilio_number, "Twiml": twiml,
            "StatusCallback": f"{base}/twilio/office-status?oc={oc.id}&token={oc.token()}",
            "StatusCallbackEvent": "completed", "Timeout": "30", "TimeLimit": str(phonebudget.limit_s("office"))}
    if oc.plan.purpose in AMD_PURPOSES:
        # Employer and family numbers are mobiles, where a voicemail may pick up. Detection
        # runs alongside the call (async), so a person who answers hears Roko at once.
        # Offices are left out: their IVR menus would read as machines.
        data.update({"MachineDetection": "Enable", "AsyncAmd": "true", "MachineDetectionTimeout": "10",
                     "MachineDetectionSpeechThreshold": "3000",
                     "AsyncAmdStatusCallback": f"{base}/twilio/office-amd?oc={oc.id}&token={oc.token()}",
                     "AsyncAmdStatusCallbackMethod": "POST"})
    r = await client().post(f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json",
                            data=data, auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=10)
    r.raise_for_status()
    oc.twilio_sid = r.json().get("sid")


async def send_digits(oc: OfficeCall, digits: str) -> None:
    """Press keys in a company's phone menu: Twilio plays the tones (out of band, so they survive any
    codec), then the call goes back to Roko's stream, which picks up where it left off."""
    base = settings.public_base_url
    stream = base.replace("https://", "wss://").replace("http://", "ws://") + "/twilio/office-stream"
    safe = "".join(ch for ch in digits if ch in "0123456789*#")[:4]
    twiml = (f'<Response><Play digits="w{safe}"/><Connect><Stream url="{escape(stream)}">'
             f'<Parameter name="oc" value="{oc.id}"/><Parameter name="token" value="{oc.token()}"/>'
             f'<Parameter name="resume" value="1"/></Stream></Connect></Response>')
    oc.reconnecting = True
    r = await client().post(f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls/{oc.twilio_sid}.json",
                            data={"Twiml": twiml}, auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=10)
    r.raise_for_status()


async def twilio_say_call(to: str, text: str, lang: str) -> None:
    """A short call back to the person that reads out the answer (Twilio's own voice)."""
    code = {"hi": "hi-IN", "en": "en-IN", "mr": "mr-IN", "kn": "kn-IN", "te": "te-IN", "ta": "ta-IN", "bn": "bn-IN"}.get(lang, "hi-IN")
    voice = f"Google.{code}-Standard-A"
    twiml = f'<Response><Pause length="1"/><Say voice="{voice}" language="{code}">{escape(text)}</Say></Response>'
    ref = "cb-" + secrets.token_hex(5)
    try:
        await phonebudget.reserve("callback", ref)
    except phonebudget.OverBudget as e:
        log.warning("call-back not placed: %s", e.reason)
        return
    await client().post(f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json",
                        data={"To": to, "From": settings.twilio_number, "Twiml": twiml,
                              "TimeLimit": str(phonebudget.limit_s("callback"))},
                        auth=(settings.twilio_account_sid, settings.twilio_auth_token), timeout=10)


CallbackFn = Callable[[str, str, str], Awaitable[None]]

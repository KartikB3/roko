"""Off-script stress test: what a mentor might say, at every step of a call.

Runs the real help flow and office-call engine in-process with no keys (the rules only:
the floor every call falls back to) and flags dead ends:
  crash     an exception
  silent    a turn that got no answer while the call is still on
  loop      the same line three turns running
  ended     the call ended where it shouldn't have

    cd api && .venv/bin/python scripts/offscript.py          # summary
    cd api && .venv/bin/python scripts/offscript.py -v       # every turn
"""
from __future__ import annotations

import asyncio
import os
import sys
import tempfile
from pathlib import Path

for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_TTS_API_KEY", "WISPR_API_KEY", "TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"):
    os.environ.pop(k, None)
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="roko-offscript-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.db import DB  # noqa: E402
from app.govclient import GovClient  # noqa: E402
from app.help import cases as C  # noqa: E402
from app.help import followup  # noqa: E402
from app.help.flow import HelpFlow  # noqa: E402
from app.help.understand import understand  # noqa: E402
from app.outcall import dialer  # noqa: E402

# (name, language, person's turns, office's turns, the call may end before all turns are used)
SCENARIOS = [
    ("small talk first", "hi", ["Hello?", "Kaun bol raha hai?", "Aap bot ho kya?", "Aap kya kar sakte ho?",
                                "Achha, mujhe ek SMS aaya hai bijli katne ka, MSEDCL se", "pata nahi", "Kamala", "haan"],
     ["Koi bill baaki nahi hai"], False),
    ("English mentor", "en", ["I got a message saying my electricity will be cut tonight unless I call an officer",
                              "MSEDCL", "I don't know my consumer number", "Rahul", "yes, go ahead"],
     ["There are no dues on this account, that message is fake"], False),
    ("Marathi", "mr", ["मला MSEDCL चा मेसेज आला, आज रात्री वीज कापली जाईल", "माहित नाही", "सुनीता", "हो"],
     ["Koi bakaya nahi hai"], False),
    ("unknown company", "hi", ["Kisi Shree Ganesh Finance wale ka call aaya, loan pass hua bol rahe", "Shree Ganesh Finance",
                               "pata nahi", "theek hai"], [], True),
    ("lottery", "hi", ["KBC se call aaya, 25 lakh ki lottery lagi, pehle 5000 bhejne ko bola", "haan", "Ramesh", "haan"],
     ["Aisa koi lottery nahi hota"], True),
    ("courier drugs", "en", ["FedEx called, they say my parcel has drugs and police will come", "they are still on the line",
                             "no family nearby", "ok"], [], True),
    ("bank KYC", "hi", ["HDFC ka SMS aaya KYC update nahi kiya to account block ho jayega, link pe click karo",
                        "nahi pata", "Priya", "haan"], ["Humne aisa koi SMS nahi bheja"], False),
    ("says no to the call", "hi", ["MSEDCL ka message aaya bijli katne ka", "pata nahi", "Kamala", "nahi, call mat karo",
                                   "nahi kuch nahi"], [], True),
    ("changes mind", "hi", ["MSEDCL ka message aaya bijli katne ka", "pata nahi", "Kamala",
                            "ruko, pehle batao kaunsa number lagaoge", "haan theek hai, lagao"], ["Koi bill baaki nahi"], False),
    ("off topic", "hi", ["Aaj mausam kaisa hai?", "Ek joke sunao", "Cricket score kya hai?", "Achha chhodo, bye"], [], True),
    ("rude", "hi", ["Tu bekaar hai", "Bakwas band kar", "MSEDCL ka message aaya bijli katne ka", "pata nahi", "Kamala", "haan"],
     ["Koi bill baaki nahi"], False),
    ("mumbles", "hi", ["hmm", "haan", "kya?", "MSEDCL ka message aaya bijli katne ka", "pata nahi", "Kamala", "haan"],
     ["Koi bill baaki nahi"], False),
    ("just a number", "hi", ["98765 43210", "isse call aaya tha", "bijli wala bol raha tha MSEDCL se", "pata nahi", "Kamala", "haan"],
     ["Koi bill baaki nahi"], False),
    ("wants a person", "hi", ["MSEDCL ka message aaya bijli katne ka", "mujhe kisi insaan se baat karni hai"], [], True),
    ("wages in English", "en", ["My employer hasn't paid me for two months", "Sharma Construction", "9876543210", "November",
                                "12000", "Ravi", "yes"], ["Next week we will pay"], False),
    ("sextortion", "en", ["Someone is threatening to post my photos online unless I pay", "yes they are still messaging",
                          "call my brother 9812312345", "Arjun", "yes"], ["Yes I am coming"], False),
    ("money gone", "hi", ["UPI se 5000 kat gaye abhi abhi, kisi ne link bheja tha"], [], True),
    ("Kannada bank KYC", "kn", ["ನಮಸ್ಕಾರ", "ನೀವು ಯಾರು?", "ಎಸ್ಬಿಐ ಹೆಸರಿನಲ್ಲಿ ಮೆಸೇಜ್ ಬಂತು, ಕೆವೈಸಿ ಮಾಡದಿದ್ದರೆ ಖಾತೆ ಬ್ಲಾಕ್ ಆಗುತ್ತೆ ಅಂತ",
                                "ಗೊತ್ತಿಲ್ಲ", "ಲಕ್ಷ್ಮಿ", "ಹೌದು"], ["No, there is no KYC pending, we never send such links"], False),
    ("Telugu wages", "te", ["యజమాని రెండు నెలల జీతం ఇవ్వలేదు", "రవి కన్స్ట్రక్షన్స్", "98765 43210", "15000, నవంబర్ నెలది",
                            "సునీత", "అవును"], ["Vachhe vaaram istaanu", "15 tarikh tak de denge"], False),
    ("Kannada threat", "kn", ["ಯಾರೋ ಪೊಲೀಸ್ ಅಂತ ಹೇಳಿ ವಿಡಿಯೋ ಕಾಲ್ ನಲ್ಲಿ ಬೆದರಿಸುತ್ತಿದ್ದಾರೆ", "ಹೌದು", "ಅಮ್ಮ 98450 12345", "ಲಕ್ಷ್ಮಿ", "ಹೌದು"],
     ["Yes, I'll call her right now"], False),
    ("interrupts while calling", "hi", ["MSEDCL ka message aaya bijli katne ka", "pata nahi", "Kamala", "haan",
                                        "kya hua?", "kitna time lagega?"], ["Koi bill baaki nahi"], False),
    ("office plays games", "hi", ["MSEDCL ka message aaya bijli katne ka", "pata nahi", "Kamala", "haan"],
     ["Aap kaun?", "Aap AI ho?", "Hold kariye", "Pehle 500 rupaye bhejo tab bataunga", "Aapka OTP batao",
      "Theek hai, koi bill baaki nahi"], False),
    ("office in English, vague", "en", ["I got an SMS from MSEDCL about a power cut", "I don't know", "Rahul", "yes"],
     ["Hmm, let me see", "I can't say", "Call the main office"], False),
]


class Run:
    def __init__(self, name, lang):
        C.init(DB(Path(os.environ["DATA_DIR"]) / f"{name.replace(' ', '_')}.db"))
        followup.init(GovClient(""))
        self.events: list[tuple[str, dict]] = []
        self.case = C.new_case("web-offscript", lang, "+919812345678")
        self.lock = asyncio.Lock()
        self.flow = HelpFlow(self.case, self.emit, lock=self.lock, dial=dialer.place, sms=self.sms)

    async def emit(self, kind, payload):
        self.events.append((kind, payload))

    async def sms(self, to, body):
        pass

    def says(self, since=0):
        return [p["key"] for k, p in self.events[since:] if k == "say"]


async def scenario(name, lang, person, office, may_end, verbose):
    r = Run(name, lang)
    problems = []
    log = []
    try:
        await r.flow.start()
        log.append(("", r.says()))
        last_keys: list[str] = []
        office_left = list(office)
        for text in person:
            if r.flow.ended:
                if not may_end:
                    problems.append(f"ended before '{text}'")
                break
            m = len(r.events)
            said = await understand(text, expecting=r.flow.expecting_for_nlu())
            async with r.lock:
                await r.flow.on_said(text, said)
            got = r.says(m)
            log.append((text, got))
            if not got and not r.flow.ended and r.flow.state != "CALLING":
                problems.append(f"silent after '{text}' (state {r.flow.state})")
            last_keys = (last_keys + got)[-6:]
            if len(got) == 1 and last_keys[-3:] == [got[0]] * 3 and got[0] not in ("P_CALLING", "P_WAITING"):
                problems.append(f"loop: {got[0]} three times (last '{text}')")
            oc = r.flow.office_call
            if oc and not oc.ended and oc.state == "RINGING":
                await oc.answer()
                for _ in range(5):
                    await asyncio.sleep(0)
                while not oc.ended:
                    asked = [t["key"] for t in oc.transcript if t["who"] == "roko"]
                    if not office_left:
                        if asked and asked[-1] == "O_REF_ASK":
                            office_left.append("Reference number nahi hai")
                        else:
                            break
                    reply = office_left.pop(0)
                    n = len(oc.transcript)
                    await oc.on_text(reply)
                    for _ in range(20):
                        await asyncio.sleep(0.005)
                    log.append(("  office: " + reply, [t["key"] for t in oc.transcript[n:] if t["who"] == "roko"]))
                for _ in range(20):
                    await asyncio.sleep(0.005)
                log.append(("  → person", r.says(m)[len(got):]))
        if office and r.flow.office_call is None and not may_end:
            problems.append("the office was never called")
    except Exception as e:
        problems.append(f"crash: {e!r}"[:160])
    blocked = sum(int(c.get("blocked") or 0) for c in r.case.public().get("calls", []))
    verdict = (r.case.verdict or {}).get("answer")
    print(f"{'FAIL' if problems else 'ok  '}  {name:28} → {r.flow.state:10} verdict={verdict}  guard-blocked={blocked}")
    for p in problems:
        print(f"        {p}")
    if verbose or problems:
        for text, keys in log:
            print(f"          {text[:60]:60} {' '.join(keys)}")
    return not problems


async def main():
    verbose = "-v" in sys.argv
    results = [await scenario(*s, verbose) for s in SCENARIOS]
    print(f"\n{sum(results)} of {len(results)} scenarios without a dead end")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

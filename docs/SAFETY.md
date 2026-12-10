# Safety and privacy

Roko talks to people at the worst moment of their week, often while a scammer is still on the other line. These rules are built into the code, not left to a model.

## What Roko will never do

- **Ask for an OTP, PIN, CVV or password.** If a caller starts reading one out, a rule catches the keyword next to 4–8 digits (written or spoken, in Hindi, Marathi or English), Roko says "Ruko! OTP kisi ko mat bataiye, mujhe bhi nahi", and the digits are removed before the transcript, the logs or any model sees them (`api/app/nlu/rules.py`, `api/app/session.py`).
- **Call anyone without a yes.** Roko places a call only after it has told the person who it will call, on which number, where that number was checked, the one question it will ask and what it will share, and the person says yes. It dials only a checked directory number or a contact the person gave on that call (an employer, a family member), at most three times a day per number, and never 112, 100, 108, 1930, 1098, 181 or 1091 (`api/app/outcall/dialer.py`).
- **Pretend to be a person.** The first sentence of every call Roko places says it is an AI assistant calling on someone's behalf; asked again, it says so again.
- **Pay, agree or share secrets on someone's behalf.** Every sentence Roko says on a call passes a code check first (`api/app/outcall/guard.py`): no paying, transferring or promising money, no agreeing, accepting, settling or signing, no OTP, PIN, CVV or password, and no digits the person did not approve. A blocked line is replaced, logged and shown on screen. If the office wants identity details, Roko says the person will call them, and ends.
- **Act on a number from a message.** A number in a suspicious message is never dialled; "unverified" directory entries are never dialled in live mode.
- **Call the person out of the blue.** Roko calls a person back only on a call they started and asked to be called back on; report calls still end with the warning that anyone calling to "recover" money is a scammer.
- **Promise the money back.** Lines are written in advance and reviewed; none promises recovery.
- **Make up a number.** A model's digits are kept only if the caller actually said them; anything failing a format check is dropped, asked again, or marked unverified for an officer.

## Consent and data

- Filing needs spoken consent after Roko reads the complaint back; the time of consent is recorded in the complaint.
- Caller numbers are masked on every screen, event, log and replay (`+91••••••5678`). Only the last four digits of an account are ever stored.
- Replays are published only after a check that no full phone number remains (`api/scripts/export_replay.py`).
- Real callers' audio should only go to paid model tiers, whose terms exclude training on it. Call records live on the voice server in Mumbai (asia-south1); a production deployment would also keep model processing in India.
- The console, call records, clips and takeover need `CONSOLE_PASSCODE` once it is set; a caller gets a signed link to their own call and case only, and an office gets a signed link to the one call it is answering. Caller audio is not kept unless `RECORD_AUDIO=1`.

## People who need a human

In the help line, a threat gets the known answer for fake police and a call to a family member the person names, with the 112 and 1930 numbers to call themselves. In the report flow, threats, extortion, sextortion, a child in danger, or a request for a person ("officer se baat karni hai", not just the word "officer" in a story) hands the call to an officer at once, with the summary, so the caller does not repeat anything. Distress slows Roko's voice and shortens its sentences.

## Honesty in the demo

Roko says it is an independent demo service, not a government helpline. In demo mode, its calls ring the office page or a test phone, never real offices, and the plan says so. Replays say whether they are a recorded call or a scripted simulation. Simulated systems (ticket system, bank lookup, SMS, scammer registry) are labelled "Simulated" wherever they appear. Computer-voiced callers are labelled as such.

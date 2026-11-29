# Safety and privacy

Roko talks to people at the worst moment of their week, often while a scammer is still on the other line. These rules are built into the code, not left to a model.

## What Roko will never do

- **Ask for an OTP, PIN, CVV or password.** If a caller starts reading one out, a rule catches the keyword next to 4–8 digits (written or spoken, in Hindi, Marathi or English), Roko says "Ruko! OTP kisi ko mat bataiye, mujhe bhi nahi", and the digits are removed before the transcript, the logs or any model sees them (`api/app/nlu/rules.py`, `api/app/session.py`).
- **Call anyone.** Updates come only by SMS, and every call ends with the warning that anyone calling to "recover" money is a scammer.
- **Promise the money back.** Lines are written in advance and reviewed; none promises recovery.
- **Make up a number.** A model's digits are kept only if the caller actually said them; anything failing a format check is dropped, asked again, or marked unverified for an officer.

## Consent and data

- Filing needs spoken consent after Roko reads the complaint back; the time of consent is recorded in the complaint.
- Caller numbers are masked on every screen, event, log and replay (`+91••••••5678`). Only the last four digits of an account are ever stored.
- Replays are published only after a check that no full phone number remains (`api/scripts/export_replay.py`).
- Real callers' audio should only go to paid model tiers, whose terms exclude training on it. Call records live on the voice server in Mumbai (asia-south1); a production deployment would also keep model processing in India.
- The public demo console shows test calls from every visitor; the live page tells visitors not to share real personal details.

## People who need a human

Threats, extortion, sextortion, a child in danger, or any request for a person hands the call to an officer at once, with the summary, so the caller does not repeat anything. Distress slows Roko's voice and shortens its sentences.

## Honesty in the demo

Replays say whether they are a recorded call or a scripted simulation. Simulated systems (ticket system, bank lookup, SMS, scammer registry) are labelled "Simulated" wherever they appear. Computer-voiced callers are labelled as such.

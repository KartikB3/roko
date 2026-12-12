# Questions judges will ask, and honest answers

Three groups: **mentors** (Round 1, at your table, testing the build), **jury** (Round 2, the pitch), and **harsh** ones (either round, meant to rattle you). Every answer is something the code or the tests back up. Where Roko is weak, the answer says so; a jury trusts the team that names its own risks.

Short answers first. If they want more, the second line is there.

---

## A. Mentor questions (Round 1)

### Build depth (50%)

**1. What's actually yours, and what's an API?**
The rules, the conversation, the safety, the directory and the phone logic are ours. APIs do three narrow jobs: Twilio carries calls, Google Cloud turns speech into text and back, Gemini guesses meaning when our rules can't.
*More:* amounts, phone numbers, banks, times and OTPs are read by our own code (`nlu/rules.py`, `numbers.py`) in Hindi, Marathi, English and the rest. Most turns never reach a model.

**2. What does the AI decide?**
Nothing that matters. It helps understand what you said. Code decides whom to call, what to say, and whether to call at all.
*More:* every sentence Roko speaks is a reviewed template; `outcall/guard.py` checks each one before it reaches the office.

**3. Show me the guard working.**
Ask Roko to call 1930, or start reading an OTP. Or open `api/tests/`: there are tests for a line that tries to pay, to agree, or to carry digits you didn't approve.

**4. Where does the bank's number come from?**
`/directory`: 26 offices, each number with the page it was read from and the date checked. An unverified entry is shown, never dialled. A number from the scam message is never dialled.

**5. How do you get through a bank's phone menu?**
`outcall/ivr.py` sorts each prompt into menu, hold, input or human, and presses keys towards the fraud desk. Honest limit: tested against recorded menus and the practice bank, not across many real banks.

**6. What happens when the bank won't talk to an AI?**
Roko joins the person into the call (a Twilio conference) and steps out. It never stays on a joined call.

**7. How many tests? What do they cover?**
475 automated tests with Twilio and models faked; 23 off-script conversations that must not dead-end; two held-out message sets scored before tuning.

### Live reliability (20%)

**8. Can I use it right now, without you?**
Yes. `/help` → Call me → your number. Without the judge code you get a one-time code first, so nobody can make Roko ring a stranger.

**9. What breaks off-script?**
Known weak spots: English heard by the Hindi model (fixed by picking English, or asking mid-call); echo when the phone sits near the laptop speakers; the southern-language lines, which a native speaker hasn't checked.

**10. What if your server or the Wi-Fi dies?**
`/watch` plays recorded calls from static files, offline. The rules work without any model; if Gemini is rate-limited, Roko still understands most turns.

**11. What if I give it a wrong-length number, a mumble, silence?**
It asks again, a limited number of times, then offers the next step. The 23 off-script scenarios cover these.

### Voice-first (15%)

**12. Is voice the main path, or a feature?**
The main path. The whole "money gone" flow is one phone call; the yes is spoken; a "haan" replaces typing anything.

**13. Why a phone call and not an app?**
The person in this moment is panicking and may have a basic phone. A phone call needs no install, no reading, no typing.

**14. Which languages, honestly?**
Hindi and English: tested on real calls. Marathi, Kannada, Telugu: built, machine-written lines. Tamil and Bengali: beta, about 45 core lines each, others fall back to English.

### User fit (15%)

**15. Who exactly is the user?**
Someone minutes after money left their account, or holding a message they're not sure about. Often older, often not comfortable with English menus, always scared.

**16. Why would they trust an AI calling their bank?**
Because it tells them the exact sentence first and waits for their yes. And because it never asks them for money or an OTP, and says so.

**17. Did any real users try it?**
Only us and family, on real phones, on 12 and 13 December. No outside users yet. Say this plainly.

---

## B. Jury questions (Round 2)

### Problem and market

**18. How big is the problem?**
1930 took 32.4 million calls in 2025, and ₹22,495 crore was reported lost (figures in `docs/COSTS.md`). Most people who lose money never report within the window that protects them.

**19. Why does the 3-day window matter?**
RBI's 2017 rule: report an unauthorised debit within 3 working days and, if it wasn't your fault, your liability is zero. Late reports lose that. Roko's first job is to make the report happen in time.

**20. Who pays?**
Not the victim. Three options, in order of how soon they could happen:
1. **Banks and offices**, for the other side of Roko (see §D below and `PROJECT.md` §16).
2. **A state 1930 line or a consumer helpline**, as an AI front desk that files structured cases.
3. **Telecoms or insurers** who carry fraud costs.

**21. What does a call cost?**
About ₹9 today (Twilio, Google Cloud speech and voice, Gemini). About ₹2.4–6 in production with an Indian carrier. At 1930's volume that's ₹8–20 crore a year, under 0.1% of the money reported lost.

### Competitive edge and adoption

**22. Who else does this?**
About 45 teams in this hackathon built a "describe it, hear SCAM or CAREFUL" checker. Some draft a 1930 complaint. None of the strong ones runs a real phone line or calls the real office; they simulate the phone in the browser.

**23. Why can't Truecaller or a bank app do this?**
Truecaller labels the caller; it doesn't act. A bank app only helps with that bank, and the person has to find it while panicking. Roko works across offices, by voice, starting from "what happened?".

**24. How does it spread?**
Through the places scared people already call: a bank's fraud line, a 1930 line, a consumer helpline. Roko as the front desk they don't have to staff.

**25. What stops a big company copying you?**
Honestly, not the code. The checked directory, the rules with sources, the safety record, and relationships with offices are what take time. A big company could; the bet is that they won't build for this moment first.

### Technical depth

**26. Walk me through one call.**
Twilio streams audio → we cut it into turns → Google speech-to-text → our rules (OTP caught here, digits removed) → Gemini only if the rules are unsure → state machine picks a template → guard checks it → Google text-to-speech → Twilio. For the office: dialer checks the NEVER list and the directory → IVR navigation → one checked sentence → conference bridge to join the person.

**27. Latency?**
I haven't published a measured figure; `/proof` shows the median reply time from real calls. The server keeps CPU always on for the finale, because voice warm-up timed out without it.

**28. Why Gemini and not Claude or GPT?**
Cost (free tier), and it only does text understanding and screenshots. A Claude fallback exists (`nlu/haiku.py`). The model is swappable because it isn't trusted with decisions.

**29. Privacy?**
Roko can't read your phone's messages: no app, no permission. An OTP never reaches a model; screenshots are masked on your device before reading; QR codes are decoded in your browser. Google's speech service does hear the audio, including spoken digits; we say so.

### Risks

**30. What's your biggest risk?**
Banks refusing to engage with an AI caller. Roko's answer is to join the person in, but at scale it needs a bank partner. That's the pilot ask.

**31. What if Roko gives wrong advice?**
It doesn't improvise advice. Every sentence is a template written from a public rule with its source. The worst failure is "didn't understand", which leads to "call your bank yourself on this number".

**32. What if scammers use Roko?**
It only calls checked office numbers, at most 3 times a number a day, after a one-time code on the caller's own phone. It can't be pointed at a victim.

**33. Regulation?**
It's an AI that says it's an AI on every call and only calls on the person's yes. Recording, consent and data storage need a proper review before any pilot; we haven't had a lawyer look at it.

---

## C. Harsh questions

**34. "Isn't this just a wrapper around Gemini and Twilio?"**
No. Turn Gemini off and Roko still works: the rules understand amounts, banks, OTPs and yes/no in seven languages. Twilio is the phone wire. The product is what decides what to say and whom to call, and that's all our code with tests.

**35. "Why not just use a general AI agent? Claude or any agent can browse ScamAdviser, ping APIs, send emails, do everything. Why this?"**
Because "do everything" is exactly what you don't want in this moment.
1. **The search is the scam.** Ask an agent to "find SBI's customer care number" and it searches the web. Fake helpline numbers in search results and map listings are a known fraud route. Roko only dials from a checked list with a source per number.
2. **The scam message is an attacker.** An agent that reads a scam message reads instructions written by a criminal ("urgent, pay the fee to this UPI ID"). It can be talked into things. Roko's rules and dial limits are code; no message can change them.
3. **The person can't use an agent right now.** They're scared, maybe on a basic phone, maybe not reading English. Roko is a phone call in their language.
4. **India's rules, not a generic trust score.** ScamAdviser rates websites. Roko checks India's own rules: RBI's `.bank.in`, TRAI sender headers, the 1600 series, the RBI 3-day clock, and it acts on them.
5. **Same answer every time, with a source.** An agent's answer varies run to run. Roko's doesn't, and a judge can read the rule it used.
6. **Cost.** ₹2–6 a call vs an agent loop with many model calls.
*The fair concession:* a general agent is far more flexible, and Roko could use one inside, behind the same guard, for things like reading a long bank reply. The model isn't the moat; the directory, the rules and the guard are.

**36. "Only three or four situations? That's narrow."**
Narrow on purpose: each one ends in a real call to an office with a checked number. Adding a situation is adding an office and its rules, not retraining anything. Roko now asks "what happened?" and finds the office, with the four situations as examples. Something it can't call about yet, it says so and doesn't pretend.

**37. "Your bank is fake."**
On stage, yes: the practice bank is labelled simulated. Roko's side is real. With the judge code, Roko dials Axis Bank's real landline; I won't file a false fraud report with a real bank in a demo.

**38. "A US number? Then it doesn't work in India."**
It rings Indian phones today; it shows as international. It can't reach Indian toll-free numbers. An Indian number needs business KYC (Exotel or Plivo, a few days). That's the first thing after today.

**39. "Why would a bank answer an AI?"**
It doesn't have to trust Roko. Roko tells the bank who it is, says one sentence, and joins the account holder in. The bank talks to its own customer.

**40. "How many real users?"**
None outside the team and family yet. The evidence I have is tests, held-out sets and our own real calls. The next step is a pilot, not more features.

**41. "Your accuracy numbers are on your own test set."**
The held-out sets were written and scored before the rules saw them; the first-run score is the one I quote (22 of 24 scams, 2 of 16 false alarms). Then the misses were fixed and became regression tests, so those sets aren't held out any more. The next unseen set is the next real score.

**42. "Machine-translated Kannada in Bengaluru?"**
Yes, and I say so on the page. Hindi and English are tested. The southern lines need a native speaker before real users; that's a day's work with the right person.

**43. "What if Roko misunderstands and calls the wrong bank?"**
It reads you the plan first: bank name, number, sentence. You say yes or no. A wrong bank never gets called without you hearing its name.

**44. "If banks pay you, whose side is Roko on?"**
The person's, and that has to be in the design, not a promise: the person-facing side stays free, its rules are public, and the office-facing product only receives what the person agreed to send. If that ever conflicts, the person side wins.

**45. "You built this in a few weeks with AI help. Can you maintain it?"**
The code is tested (475 tests), documented (`docs/PROJECT.md`), and every rule has a source. I understand every part: ask me about any file.

**46. "What would you cut?"**
Shield and WhatsApp aren't proven; I'd drop them from the pitch and keep "money gone" and "is this real?".

---

## D. The other side of Roko: selling to offices

Roko calls offices. The same engine can work **for** offices. Two ways to sell it, smallest first.

### 1. An add-on: "Roko-ready"

For banks, DISCOMs, telecoms that already have a call centre and a chatbot.

| Capability | What the office gets |
|---|---|
| **Structured case in, not a panicked call** | When Roko calls, the office's system receives the case first: amount, time, reference, account ending, what the person approved. No 4-minute "please repeat" |
| **"Is this from you?" check** | An office registers its real numbers, sender headers, domains and UPI IDs. Roko (and its checker) can then say "this message is really from MSEDCL" or "this isn't MSEDCL's" with the office's own data |
| **The guard as a service** | The office's own bot runs every outgoing sentence through Roko's guard: no OTP requests, no promises, no unapproved digits |
| **Liability-clock alerts** | The office sees which reports are inside RBI's 3-day window |

### 2. A full voice front desk

For offices with no call centre in local languages: cooperative banks, smaller DISCOMs, municipal offices, labour departments.

- Answers calls in Hindi, Marathi, Kannada, Telugu, English (Tamil, Bengali beta).
- Takes the case by voice, reads back a plan, files it in the office's system.
- Same templates-plus-guard design, so the office knows exactly what it will and won't say.

### How to say it to the jury (20 seconds)

> "The person-side is free: that's how Roko earns trust. The office-side is what we sell: an add-on that receives a structured case instead of a panicked caller and lets the office say 'this message is really ours', or a full voice front desk for offices that don't have one."

**Be honest that this is a plan.** No office has agreed to anything. The first step is one pilot.

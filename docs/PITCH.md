# Roko: pitch scripts, 13 Dec 2026

Round 1 (mentors, 2:30–4:30): **4 minutes including Q&A.** Talk about 2 minutes, demo about 1 minute, leave about 1 minute for questions.
Round 2 (top 15, 5:00–6:30): **6 minutes on stage.** Full demo: missed call, then son, then Axis.

Before each round:
- Health check: https://roko-voice-l6pfeejsqa-el.a.run.app/api/health
- Your phone charged, call waiting on, and the phone hotspot on, not the venue Wi-Fi.
- `/help` open on the laptop as a fallback (judge code ready, "The bank answers on this page" unticked, second phone = your number).

Honesty lines that never change:
- "A member of our team answers as the office." Today is Sunday, offices are closed, and we never send a false fraud report to a real bank.
- "About 20 people at the venue", not "a survey".
- "No outside users yet; 29 real calls of team testing."

---

## 5-minute slot, no slides: 3 minutes of demo, 2 minutes of questions

Use this if there's no projector or the slot is 5 minutes. The laptop shows `/help`, turned towards the judges.

**0:00. Hook while the judge dials (20 s)**
> "Your parents get these messages every day. The only sure check is to call the real person or the real office, and they never do. Roko makes the call for you. Please give a missed call to this number: it's free." *(+1 949 368 0637)*
> "Today is Sunday and offices are closed, so I'll answer as the son and as the bank. Roko says so on the call."

**0:20. Son (70 s)**
- The judge says "haan", then reads: "Mere bete ke naam se message aaya: Mummy, accident ho gaya, 50,000 bhejo is number pe."
- You: "Flagged by a rule, not a guess. Watch: it refuses the number in the message." The judge gives your number, a name, then "haan".
- Your phone rings. As the son: "Nahi, maine koi message nahi bheja."

**1:30. Axis (80 s)**
- The judge: "Haan, mere Axis account se pandrah hazaar chale gaye."
- You, pointing at the screen: "The RBI clock: report within 3 working days and you lose nothing. The bank letter and the 1930 complaint are already drafted."
- "Haan" to the plan. Your phone rings. As Axis: "Axis Bank, how may I help you?" Roko says one sentence and joins the judge in. As the bank: "Ma'am, I've noted the dispute and I'm blocking your card now."

**2:50. One line to close (10 s)**
> "We asked about 20 people here this morning: most victims are elderly, and half let it go because the process is too hard. Roko does the process and pulls you in only when needed."

**3:00–5:00. Questions** (`docs/QA.md`). Bring in on your own if there's room:
- "AI understands, code decides: never dials 112 or the scam's number, nothing without your yes, OTPs never reach a model. 508 tests."
- "Someone here told us about army scams this morning; we added that rule an hour later. Try it."

If time is short: stop after the son and say, "It does the same for money gone: calls the bank and joins you in."
If no ring-back within 15 s: "Some phones block international calls." Use Call me on `/help`.

---

## Round 1: 4 minutes (mentor at the table)

**0:00. Hook (20 s)**
> "When a message says 'Mummy, accident ho gaya, 50,000 bhejo', the only sure way to know is to call your son. When money goes from your account, the only fix is to call the bank in time. Older people don't make those calls. Roko makes the call for you."

**0:20. Evidence (25 s), slide 3**
> "We spoke to about 20 people here today. The victim is usually elderly. About 10 just let it go: the process felt too slow, or they didn't know it. The ones who complained gave up within days; only one to three filed an FIR. Nationally, 72% of victims get nothing back, even though most told their bank within a day."

**0:45. Demo (75 s): the son check only**
> "Give Roko a missed call on this number." *(The mentor dials +1 949 368 0637; it rings back in about 10 s.)*
> "Tell it: 'Mere bete ke naam se message aaya hai, accident ho gaya, pachaas hazaar bhejo is number pe.'"

While it runs, point at the laptop:
- "It flagged the family-in-trouble pattern by rule, not by a model's opinion."
- "It refuses the number in the message, and asks for the son's real number." (Mentor: give **your** number.)
- "It reads the plan back and dials only after a yes."

Your phone rings. You are the son: "Nahi, maine koi message nahi bheja."
> "The mentor hears: it was a scam. One question, one real person, under a minute."

**2:00. How it holds up (20 s)**
> "AI only understands. Code decides: it never dials 112 or 1930, never dials the message's number, an OTP never reaches a model, and every sentence Roko says is checked before it's spoken. 508 tests; 39 of 39 scams caught, no genuine message flagged."

**2:20. Ask (10 s)**
> "Money gone, wages owed, threats: the same agent calls the bank or the employer and pulls you in only when needed. Ask me anything."

**2:30–4:00. Q&A.** Answers are in `docs/QA.md`. The likely three:
- *"Is that a real call?"* "Yes, real phones through Twilio. Your phone, my phone. Today a team member plays the office, because it's Sunday and we won't file false reports with a real bank."
- *"Why not just ChatGPT?"* "A chatbot talks. Roko dials, works the phone menu and joins you in, and a scam message can't argue with code."
- *"Army scams?"* "People here told us that today. We added a rule for it right after: try it."

If the missed call doesn't ring back within 15 s: "International calls can be blocked; let me use Call me," and start it from `/help` with the mentor's number.

---

## Round 2: 6 minutes (on stage)

**0:00. Hook (30 s), slide 1**
> "Every day the average Indian gets 13 scam messages. The message says 'tonight', 'accident', 'your account is blocked'. There's always one sure check: call the real person, call the real office. The people who get scammed, mostly our parents, never make that call. Roko makes the call for you."

**0:30. Problem and evidence (40 s), slides 2–3**
> "₹22,495 crore lost in 2025. 72% of victims recover nothing, even when they tell the bank in time. This morning we asked about 20 people here. Same story every time: an elderly parent; about half let it go because the process is slow or unknown; those who complained gave up in days; one to three filed an FIR. When we described an agent that does the calls and the paperwork, and only pulls you in when needed, they couldn't believe it went that far. So let me show you."

**1:10. Live demo (3 min): one call, two problems**

Set-up line:
> "One of you, please give a missed call to this number. It costs you nothing. Today is Sunday and offices are closed, so I'll answer as the son and as Axis Bank, and Roko will say so honestly."

The judge dials +1 949 368 0637. Roko rings back and asks, "Did you give a missed call?" The judge says "haan".

**Problem one: the son (about 80 s)**
- The judge reads: "Mere bete ke naam se message aaya: Mummy, accident ho gaya, 50,000 bhejo is number pe…"
- Narrate: "Family in trouble, a new number, money now: flagged by rule."
- Roko refuses the message's number. The judge gives yours. Name, then "haan" to the plan.
- Your phone rings. As the son: "Nahi, maine koi message nahi bheja, main theek hoon."
- Roko to the judge: "It was a scam… Anything else?"

**Problem two: Axis (about 100 s)**
- The judge: "Haan, mere Axis account se pandrah hazaar chale gaye, maine nahi bheje."
- Narrate: "Now the RBI clock: report within 3 working days and your liability is zero. That's the date it just told you. The bank letter and the 1930 complaint are already drafted, on screen."
- Plan → "haan". Your phone rings. As Axis: "Axis Bank customer care, how may I help you?"
- Roko says its one sentence, then **joins the judge into the call** and leaves.
- To the judge, as the bank: "Ma'am, I've noted the ₹15,000 dispute and I'm blocking your card and UPI now. Please don't share any OTP."
> "That's the moment: Roko got the bank on the line and handed you the call. No hold music, no menu, no English website."

**4:10. Why it's safe (45 s), slide 10**
> "The AI understands; our code decides. It never dials 112 or 1930. It never dials the number in a scam. Nothing is dialled without your yes to a plan that names the number and the sentence. An OTP never reaches a model. Every sentence is checked before it's spoken. 508 tests, 39 of 39 scams caught, zero genuine messages flagged, and 22 of 24 on a held-out set it had never seen."

**4:55. Business and next (45 s), slides 7 and 13**
> "Free for people. Paid for by banks, power boards and cyber cells, who get an office side that answers Roko in seconds and complaints that arrive pre-filled. A call costs ₹2–6 in production. Next: an Indian number, a pilot with one bank or power board, and, from today's conversations, Roko staying with a complaint until the refund or the FIR, because that's exactly where people give up."

**5:40. Close (20 s)**
> "Your parents won't call the bank. They won't call their son to check. Roko will: in Hindi, Marathi, Kannada, Telugu or English, from a missed call. Thank you."

**Fallbacks**
- No ring-back within 15 s: "Some phones block international calls." Use Call me from `/help` with the judge's number and your number as the second phone.
- Your phone doesn't ring for the son or Axis within 20 s: show the laptop timeline and say, "Roko tried, and it would call back with the answer."
- Total network failure: `/watch` has recorded calls. Say they're recordings.
- Running long: skip Axis after the son. "It does the same for money gone: calls the bank and joins you in."

---

## 3-minute speech: Roko end to end, then the son demo

About 150 words a minute. The intro is about 160 words, then the demo, then a 20-second close.

**0:00. Who it's for (20 s)**
> "My mother gets scam messages every week: 'your power will be cut tonight', 'your account is blocked', 'Mummy, accident ho gaya, paise bhejo'. There's always one sure way to check: call the real office, or call the real person. She never does. Nobody does. The number is fake, the queues are long, the websites are in English. **Roko makes that call for you.**"

**0:20. What it does (45 s)**
> "You reach Roko from any phone. Even a free missed call works: it rings you back, in Hindi, Marathi, Kannada, Telugu or English.
> You tell it what happened, and it handles the whole thing:
> **Is this message real?** It checks it against India's own rules, like RBI's bank.in and TRAI's sender codes, then calls the real office on its official number and asks.
> **Money gone?** It starts RBI's three-day clock, calls your bank's fraud line, and joins you into the call, with the bank letter and the 1930 complaint already written.
> **Wages not paid?** It calls the employer and follows up. **Threatened?** It tells you it's fake and calls your family.
> And it never acts without your yes."

**1:05. Why it's safe (15 s)**
> "The AI only understands. Our code decides: it never dials the number in a scam, never dials 112 or 1930 for you, and an OTP never reaches a model."

**1:20. Demo (80 s)**
> "Let me show you one. Please give a missed call to this number." *(+1 949 368 0637)* "It's Sunday and offices are closed, so I'll answer as your son, and Roko will say so."
- Ring-back: the judge says "haan", then reads: *"Mere bete ke naam se message aaya: Mummy, accident ho gaya, 50,000 bhejo is number pe."*
- You: "It's flagged by a rule. Watch: it won't call the number in the message." The judge gives your number, a name, then "haan".
- Your phone rings. As the son: "Nahi, maine koi message nahi bheja, main theek hoon."
- The judge hears: it was a scam.

**2:40. Close (20 s)**
> "This morning we asked about 20 people here. The victims are mostly elderly; half let it go because the process was too hard; those who complained gave up in days. One of them told us about army scams, so we added that rule an hour ago. Roko does the calls and the process, and pulls you in only when it needs you. Thank you."

If the demo runs over: skip the close and go straight to questions. If no ring-back within 15 s: "Some phones block international calls," and use Call me on `/help`.

---

## The questions most likely to come, with answers

Keep each answer to two sentences, then stop.

**1. "Was that a real call?"**
Yes: real phones over Twilio, your phone and mine. Only the office was played by me, because it's Sunday and we won't send a false fraud report to a real bank; Roko says that on the call.

**2. "Why not just use ChatGPT, or an agent like Claude?"**
A chatbot gives advice; Roko dials, works the phone menu and joins you in, from a missed call, in your language. And a scam message can argue with a chatbot, but not with code: the model only fills in facts, and our rules decide.

**3. "Will a bank even talk to an AI?"**
Often not, so Roko doesn't try to negotiate: it says one sentence and joins the customer in, so the bank hears its own customer. Next is an "office side" for banks: their own agent that answers Roko in seconds.

**4. "What if Roko gets it wrong?"**
It never says "safe", only "no red flags", and it offers to ask the real office. We test 39 scams and 33 genuine messages, including tricky near misses, on every change, and a held-out set it had never seen: 22 of 24 caught.

**5. "Couldn't a scammer use Roko to harass people?"**
It calls only checked official numbers, or a family number you give it for one yes/no question. There's a one-time code before Call me, a daily limit per number, and a spend cap; emergency numbers are blocked in code.

**6. "What about privacy? OTPs?"**
An OTP spoken on a call is caught by rules and stripped before any model sees it; screenshot codes are blacked out on your phone. Roko can't read your SMS at all: it only sees what you say or paste.

**7. "How do you make money?"**
Free for people. Banks, power boards and telcos pay because scammers impersonate them: they'd get an office side that answers Roko, and cyber cells get complaints that arrive filled in.

**8. "What does a call cost?"**
In our prototype about ₹9 a call: Twilio for the line, Google for speech and voice, Claude or Gemini for understanding. In production on an Indian number, ₹2.4–6 for a 4-minute call; a message check costs almost nothing.

**9. "Why a US number?"**
It was the quickest to set up for a prototype; an Indian number needs business KYC, which takes a few days. Its limits: calls show as international, and it can't dial Indian toll-free numbers. That's the first thing after today.

**10. "How is this different from Truecaller, Sanchar Saathi or 1930?"**
They label a number or take your report after the loss. Roko checks the message itself, asks the real office or person before you pay, and when money's gone it does the calling for you.

**11. "Do you have users?"**
No outside users yet: 29 real calls of team testing, all on our /proof page. Today we talked to about 20 people here, and built the army-scam rule from what they told us.

**12. "My grandmother has a basic phone. Can she use it?"**
Yes: a missed call from any phone, and Roko rings back. No app, no internet, no reading needed.

**13. "Indian speech is messy. Does it understand Hinglish?"**
Mostly: Google's speech service, then Claude, with our rules catching amounts, numbers and yes/no. When speech gets it wrong (we saw "accident" heard as something else this morning), Roko reads the plan back before it does anything, and we fixed that exact case.

**14. "What if the 'son's number' I give is also the scammer's?"**
Roko refuses the number in the message and asks for the one you already have saved. If they're the same, it says so and won't call.

**15. "Isn't an AI calling people legally tricky?"**
Roko says it's an AI in its first sentence, calls only after the person agrees to a plan, and never pays, promises or shares account details: every sentence is checked by code before it's spoken.

**16. "What did you build yourselves?"**
The conversation logic, the 30+ scam rules with sources, the directory of checked numbers, the safety checks and the call joining. We use Twilio for phone lines, Google for speech and voice, and Claude and Gemini only to understand what people say.

**17. "What's hard to copy?"**
The rule book with a source for each rule, the checked directory of official numbers, and the shared scam memory that grows with every check. Plus the office side: each bank that joins makes every check faster.

**18. "What would you do next, with money or a mentor?"**
An Indian number, then one pilot with a bank or a power board. And from today's conversations: Roko staying with a complaint until the refund or FIR, because that's exactly where people give up.

**19. "How fast does it reply?"**
About 4 seconds a turn when we measured on 12 December, with the free model. Claude now answers first; we haven't re-measured on phone calls yet, and our target is under 3 seconds.

**20. "Why should this win?"**
Every other tool tells you what to do. Roko does it: it makes the call, in your language, from a missed call, and pulls you in only when it needs you.

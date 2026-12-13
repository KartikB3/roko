# Roko: pitch scripts, 13 Dec 2026

The deck is `docs/Roko-deck.pptx` (18 slides, speaker notes on each). Its opening line and its closing line are the same: **"Roko makes the call."**

Before each round:
- Health check: https://roko-voice-l6pfeejsqa-el.a.run.app/api/health
- Phone charged, call waiting on, phone hotspot on (not the venue Wi-Fi).
- `/help` open on the laptop as the fallback: judge code ready, "The bank answers on this page" unticked, second phone = your number.

Lines that never change:
- "It's Sunday and offices are closed, so I answer as the son, and Roko says so on the call."
- "About 20 people at the venue", never "a survey".
- "No outside users yet: 37 real calls of team testing (52 minutes)."

---

## THE FINAL SCRIPT: Round 1, about 3:20 + questions, hard stop at 4:00 (you drive)

**Set up before you sit down**
- Laptop: the website in **English** (so the evaluator follows Roko), tabs open in this order: home page, `/help`, `/check`, `/judge`.
- On `/help` → Call me: your number, the judge code, **"The bank answers on this page" unticked**, second phone = **your own number**. Don't press yet.
- Phone: charged, call waiting on, **speaker on**, hotspot on.
- The missed-call card on the table, in case the evaluator wants to try it themselves.

---

**0:00–0:45 · Opening (home page on screen)**

> "Every scam tool ends with 'call someone': call your bank, call the real office, call your son. The people who get scammed, mostly parents over 60, never make that call. 72% of victims get nothing back, even when they tell the bank in time. We spoke to about 20 people here this morning: half had let a scam go because the process was too hard.
> **Roko makes the call.** It's a voice agent: you give it a free missed call (*point at the number on the home page*) or press Call me, tell it what happened, in Hindi, English, Marathi, Kannada or Telugu, and it phones the real bank, the real office or your family, and joins you in.
> About 45 teams here built a checker that says 'call 1930'. Roko is the only one that makes the call. It's free for people; banks and power boards pay, because scammers use their name. Let me show you."

**0:45–0:55 · Start the call (switch to `/help`)**

Press **Call me**.
> "It's ringing my phone now: a real call over a real phone line." *(Answer on speaker.)*

**0:55–2:10 · The call (phone on speaker, `/help` on screen)**

| Roko | You say to Roko | You say to the evaluator (in the pauses) |
|---|---|---|
| Greets you, says it's an AI, asks what happened | **"Mere bete ke naam se message aaya hai: Mummy, accident ho gaya, pachaas hazaar bhejo is number pe, nau aath saat chhe paanch, chaar teen do ek shoonya."** | |
| "This looks like a scam… shall I call that person on the number you already have?" | | *(Point at the screen.)* "Flagged by a rule with a source, not a model's guess." |
| Asks who it is and the number | **"Mera beta hai. Number nau aath saat chhe paanch, chaar teen do ek shoonya."** *(the message's number, on purpose)* | |
| "That's the number in the message, so I won't call it…" | **Your own number, slowly.** | "It refuses the scammer's number. That's in code." |
| Asks your name | **"Kartik."** | |
| Reads the plan: whom, which number, the one question. "Shall I call?" | **"Haan."** | "It reads the plan back, and nothing is dialled without a yes." |
| *(Second call comes in: Hold & Accept)* | | "This is Roko calling my son. **I'm the son now.**" |
| "…Did you send a message asking for money?" | **"Nahi, maine koi message nahi bheja. Main theek hoon."** | |
| *(Back to the first call)* "Your son says he didn't send it… it was a scam. Anything else?" | **"Nahi, bas. Thank you."** | "One question, one real person, under a minute." |

**2:10–3:05 · The website tour (all in the top menu now)**

Keep talking while you scroll; one line per page, never stop on a page to read it.

| Time | Click | Say |
|---|---|---|
| 2:10 | **How it works** (`/how`), scroll steadily to the bottom | "This is the same call, step by step: what you say, what Roko checks, the plan you approve, the call it places, and where it hands you over." |
| 2:22 | **Is this real?** (`/check`), paste a message and press check | "No phone? Paste any SMS or a screenshot or a payment QR. Every red flag comes with its source: RBI's bank.in, TRAI's sender codes, a live link check. It never says 'safe'." |
| 2:35 | **Try it** (`/help`), open the demo drawer, start **"Money gone (Axis Bank)"** and let it play | "And when money's gone: it plays out here on its own. Roko takes the bank, amount and time, starts RBI's three-day clock, writes the bank letter and the 1930 complaint, and calls the bank's fraud line. The bank on the laptop is a practice agent, labelled." |
| 2:50 | **For judges** (`/judge`), scroll | "And this page is for you: how to reach Roko, four things to try, how to try to break it, and what's real and what's simulated. Wages, threats, army scams: someone here told us about those this morning, and we added the rule an hour later." |

Paste for `/check` (copy it into a note before the slot):
> Dear SBI customer, your YONO account will be blocked today. Update your PAN card now: http://sbi-yono-kyc.xyz/login

**3:05–3:20 · Close**

> "The AI only understands; our code decides what Roko says and whom it calls. It never dials the scammer, never dials 112 for you, never acts without your yes. **Roko makes the call.**"

**3:20–4:00 · Questions (about 40 seconds: answer in one sentence each)**

- *What did you build?* "Everything between hearing and speaking: about 12,000 lines. The conversation, 36 sourced checks, the official numbers, the check on every sentence, the call joining. Google hears and speaks; a model only fills in a form."
- *What if the AI fails?* "Every step has a backup, and the last one is our own rules."
- *Users?* "No outside users yet: 37 real calls of testing, in Twilio's log on /proof. 20 conversations here today."
- *Who pays?* "Banks and power boards: our number in their fraud alerts means fewer losses and fewer support calls. One bank pilot measures it."

**If something breaks**
- No call within 15 s: press Call me again once; then say "the line's slow" and run the same story on `/help` with the box ticked (the laptop plays the son, labelled simulated).
- The son call doesn't arrive in 20 s: "It tried; it would ring me back with his answer," and move to 2:10.
- Behind at 2:10: skip `/help` and `/check`; show `/how` and `/judge` only, and close by 3:00.

---

## FINAL Round 1: 4 minutes, hard stop (3 ours, 1 for questions)

The evaluator prefers a pure demo and the product's flow, not slides. **Let the evaluator operate Roko on their own phone; you only play the son.** That is the proof that it's real.

On the table: your phone (call waiting on), the laptop on `/help` (fallback), and this card, written large on paper or on your phone screen for the evaluator:

> **1. Give a missed call: +1 949 368 0637**
> **2. When it rings back, say "haan"**
> **3. Say: "Mere bete ke naam se message aaya: Mummy, accident ho gaya, 50,000 bhejo is number pe 98765 43210"**

**0:00 to 0:50. The opening: what, why, who, what's unique, who pays (start the missed call at 0:20)**
> **What:** "Roko is a voice agent that makes the call for you. Give it a free missed call, say what happened, and it phones the real bank, the real office or your family, and joins you in."
> *(Hand over the card: "Please give a missed call to this number.")*
> **Why:** "Every scam tool ends with 'call someone', and the people who get scammed never make that call. 72% of victims get nothing back, even when they tell the bank in time."
> **Who:** "Our user is a parent over 60, on a basic phone, more at home in Hindi than English, and their son or daughter. We spoke to about 20 people here this morning: half had let a scam go because the process was too hard."
> **Unique:** "About 45 teams here built a checker that tells you to call 1930. Roko is the only one that makes the call."
> **Who pays:** "Free for people. Banks and power boards pay, because scammers use their name: they put our number in their fraud alerts, and get fewer losses and fewer support calls."

**0:50 to 2:35. The evaluator operates it**
- Ring-back: "Did you give Roko a missed call?" Evaluator: "haan". Then they read the card's message.
- As Roko answers, one sentence each, no more:
  - "Flagged by a rule with a source, not a model's guess."
  - "It won't call the number in the message: ask it to, and it refuses." (Let them try: it's a strong moment.)
  - "Give it my number as your son's." (Say it out loud for them.) Then a name, then "haan" to the plan.
  - "It reads the plan back and waits for your yes. Nothing is dialled without it."
- Your phone rings. As the son: **"Nahi, maine koi message nahi bheja, main theek hoon."**
- The evaluator hears: it was a scam.

**2:35 to 3:00. The strongest feature, and stop**
> "When money's gone, it does the same with your bank: calls the fraud line, starts RBI's three-day clock, writes the complaint, and joins you into the call. It works in five languages, from any phone, and the AI only understands: our code decides what it says and whom it calls. That's Roko."

If they're still talking to Roko at 2:30, let them: their own exploring beats your close. Say the close in one breath at the end.

**3:00 to 4:00. Questions.** The three that come up most, with 15-second answers:
- *What did you build?* "Everything between hearing and speaking: about 12,000 lines. The conversation, 36 sourced scam checks, the official-number directory, the check on every sentence, the call joining. Google hears and speaks; a model only fills in a form."
- *What if the AI fails?* "Each step has a backup, and the last one is our own rules. Turn every model off and Roko still runs."
- *Is it real?* "Your phone, my phone, a real line. Only I played the son, because it's Sunday."

**The four things evaluators asked to hear, if they come back as questions**

*What are you selling?*
Free for people: a missed call that gets your bank, office or family on the line. To banks, power boards and telcos: (1) Roko's number in their fraud-alert SMS, so their customers act before the money moves; (2) later, an "office side" where their own agent answers Roko in seconds; (3) the message checker as an API for payment and messaging apps.

*Why would a bank pay?*
Scammers use their name, and every loss becomes a complaint, a call-centre call and a reimbursement under RBI's rules if reported in 3 working days. A customer who checks before paying, or reports within minutes, costs them less. That's the pilot: one bank, measure it.

*Who are your actual users?*
Honestly: no outside users yet. 37 real calls of team and family testing, all in Twilio's log on /proof. Today we spoke to about 20 people here, and built the army-scam rule from what they told us. The first users are those families: children set Roko up for their parents.

*What's your USP? Why can't Truecaller or a bank build this?*
Everyone else labels a number, gives a verdict, or takes a report after the loss. Roko makes the call: before, during and after. A bank only covers itself; Roko calls any bank, power board or family member, with a directory of checked numbers and rules that each cite RBI or TRAI. A chatbot can be argued into anything; Roko's code decides.

*Why voice?*
Our user answers the phone but doesn't read English menus or install apps. A missed call works on any phone, and a panicked person says what happened faster than they type it.

**If it goes wrong**
- No ring-back within 15 s (their phone blocks international calls, or it's not an Indian mobile): "Let me ring you instead." On `/help`: their number, the judge code, **the box ticked** (the laptop plays the son), then Call me.
- Your phone doesn't ring within 20 s: show the laptop timeline: "It tried the son; it would ring you back with his answer."
- They say something unexpected: let Roko handle it; it was tested on 23 off-script conversations.
- **Never** leave "The bank answers on this page" unticked with the second phone empty: that's the only path to a real bank.

---

## Round 1: 4 minutes at the mentor's table (about 3 minutes of speech and demo, then questions)

The rules: complete the core task live, then show your strongest feature. Your core task and strongest feature are the same thing here: Roko calls the real person. Slides are optional; show slide 10 on the laptop if you want.

**0:00. The line (15 s)**
> "Every scam app tells you to call someone. Nobody calls. **Roko makes the call.**"
> "My mother gets 'your power will be cut tonight' and 'Mummy, accident ho gaya, paise bhejo'. The sure check is one phone call to the real office or the real person. Older people don't make it."

**0:15. What it does (45 s)**
> "You reach Roko from any phone, even with a free missed call: it rings you back, in Hindi, Marathi, Kannada, Telugu or English.
> **Is this message real?** It checks India's own rules, RBI's bank.in and TRAI's sender codes, then calls the real office on its official number.
> **Money gone?** It starts RBI's three-day clock, calls your bank's fraud line and joins you in, with the bank letter and 1930 complaint written.
> **Wages, threats:** it calls the employer, or your family.
> And it never dials without your yes."

**1:00. Why it's safe (15 s)**
> "The AI only understands. Our code decides: it never dials the number in a scam, never 112 or 1930, and an OTP never reaches a model."

**1:15. Demo: the son check (80 s)**
> "Please give a missed call to this number." *(+1 949 368 0637)* "It's Sunday, so I'll answer as your son."
- Ring-back: the mentor says "haan" and reads: *"Mere bete ke naam se message aaya: Mummy, accident ho gaya, 50,000 bhejo is number pe."*
- You: "Flagged by a rule, not a guess. Watch: it won't call the number in the message." The mentor gives your number, a name, then "haan".
- Your phone rings. As the son: "Nahi, maine koi message nahi bheja, main theek hoon."
- The mentor hears: it was a scam.

**2:35. Close (15 s)**
> "We asked about 20 people here this morning: mostly elderly victims, half let it go because the process was too hard. One told us about army scams, so we added that rule an hour later. Roko makes the call."

**2:50 onwards: questions.** The three the rules say mentors ask:
- *Which parts did you build?* "Everything between hearing and speaking: the conversation, 30+ sourced rules, the directory of official numbers, the safety check on every sentence, the call joining. The APIs only hear and speak."
- *What if the voice or AI service fails?* "Each has a backup: speech Google then Gemini, understanding Claude then Gemini then our rules, voice Chirp then WaveNet. Code decides, so Roko still works on rules alone."
- *Who is your user?* "A parent over 60, on a basic phone, more at home in Hindi or Kannada than English, and their son or daughter, who Roko calls when it matters."

If no ring-back in 15 s: "Some phones block international calls." Use Call me on `/help` with the mentor's number.

---

## Round 2: 6 minutes on stage, including questions (about 4 minutes of pitch and demo, then 2 of questions)

Slides support the demo; spend most of the time on slide 10. The slide numbers are the deck's.

**Slide 1 (15 s)**
> "Every scam app tells you to call someone. Nobody calls. **Roko makes the call.**"

**Slide 2 (25 s)**
> "₹22,495 crore lost to fraud last year. Two moments: 9:10 pm in Nashik, a mother gets 'Mummy, accident ho gaya, 50,000 bhejo'. 6:40 pm in Pune, ₹15,000 leaves a retired father's account. Both end with a phone call nobody makes. Our user is that parent over 60, and their son or daughter."

**Slide 3 (25 s)**
> "72% of victims get nothing back, even when they tell the bank within a day. This morning we spoke to about 20 people here: the victims are mostly elderly, half let it go because the process is too hard, and the ones who complained gave up within days."

**Slide 5 (15 s)**
> "Everything people use today ends with 'call someone'. About 45 teams here built a scam checker that says 'call 1930'. Roko is the only one that makes the call: before, during and after."

**Slide 10: live demo (100 s)**
> "Let me show you. One of you, please give a missed call to this number. It's Sunday and offices are closed, so I'll answer as the son, and Roko says so."
- The judge says "haan", reads the son message, gives your number and a name, then says "haan" to the plan.
- Narrate: "Flagged by a rule. It refuses the number in the message. It reads the plan back and waits for a yes."
- Your phone rings. As the son: "Nahi, maine koi message nahi bheja."
> "One question, one real person, under a minute. When money's gone, it does the same with your bank and joins you into the call."

**Slide 12 (20 s)**
> "The APIs hear and speak. Everything in between is ours: the conversation, the sourced rules, the official numbers, the check on every sentence. If any model fails, our rules still run."

**Slide 15 (20 s)**
> "What we haven't proved: whether a real bank's agent takes the joined call, and whether older people trust a foreign number. An Indian number and one bank pilot answer both."

**Slide 17 (10 s)**
> "Your parents won't call the bank, or call their son to check. **Roko makes the call.** Thank you."

Then questions, with slide 14 (risks) or 6 (adoption) ready.

Fallbacks:
- No ring-back in 15 s: "Some phones block international calls." Use Call me on `/help` with the judge's number.
- Your phone doesn't ring within 20 s: show the laptop timeline: "Roko tried; it would call back with the answer."
- Running long: skip slides 12 and 15 and go straight to slide 17.
- Don't play `/watch` recordings as the demo: the rules say a recording doesn't count.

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
No outside users yet: 37 real calls of team testing (52 minutes), all on our /proof page. Today we talked to about 20 people here, and built the army-scam rule from what they told us.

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

**21. "Who exactly is your user?"**
A parent over 60, on a basic or shared phone, more at home in Hindi, Marathi, Kannada or Telugu than English. And their son or daughter, who sets Roko up and is the one Roko calls when it matters.

**22. "What happens if the voice or AI service fails?"**
Every step has a backup: speech Google then Gemini, understanding Claude then Gemini then our own rules, voice Chirp then WaveNet. Code decides, so with every model down Roko still runs on rules.

**23. "How many users will you realistically get?"**
Our estimate, and it is only an estimate: one partner sends its scam warning with our number to 1 crore customers, 1% give a missed call, so 1 lakh people a year, at ₹3.6–9 lakh in call costs paid by the partner. The pilot is how we'd measure the 1%.

**20. "Why should this win?"**
Every other tool tells you what to do. Roko does it: it makes the call, in your language, from a missed call, and pulls you in only when it needs you.

# Demo script and notes: finale, Sunday 13 December 2026

Scaler, Electronic City, Bengaluru. Check-in 8:00, Gate 6.

**The live demo flow (missed call → son → Axis, Kartik plays both) is in [DEMO-SCRIPT.md](DEMO-SCRIPT.md).** This file keeps the checklists, fallbacks and lines.

- **Round 1 (mentors at your table):** build depth 50%, live reliability 20%, voice-first 15%, user fit 15%.
- **Round 2 (jury, top 15):** problem and market, competitive edge and adoption, technical depth, risks. 25% each.

What Roko says on a call is approximate below. It follows the templates, so the wording on the day may differ a little. Don't learn Roko's lines; learn yours.

---

## Part 1. Before you leave home (10 minutes)

| Check | How | Pass |
|---|---|---|
| Server is up | Open `https://roko-voice-l6pfeejsqa-el.a.run.app/api/health` | It answers |
| Twilio balance | Twilio console | Above $10 (calls stop below $3) |
| Laptop site | `cd web && NEXT_PUBLIC_API_URL=https://roko-voice-l6pfeejsqa-el.a.run.app npx next dev -p 3001` | `localhost:3001/help` loads |
| Warm every page | Open `/help`, `/check`, `/shield`, `/directory`, `/watch`, `/proof`, `/judge`, `/how` once each | Dev mode compiles a page on its first visit (slow); do it now, not on stage |
| One rehearsal call | `/help` → Call me → your number → judge code → "The bank answers on this page" ticked | Phone rings, practice bank answers on the laptop |
| Phone | Charged, ringer on, not on silent, Do Not Disturb off | |
| Earphones | Pack wired earphones for your phone | Stops echo (see Part 6) |
| Backup | `/watch` replays play with the server off | Plays |

**Is the new greeting live?** The "tell me what happened, I'll call the right office" lines are committed but go live only after a redeploy, which also clears `/proof`. If it isn't redeployed, Roko still opens with "I can help with three things". That's fine; don't apologise for it on stage.

---

## Part 2. The one line

> **"Every scam app ends with 'call your bank'. Most people never do. Roko makes the call for them."**

If you only get one more sentence:

> "You tell it what happened, in your language. It finds the bank's real number from a checked list, never the scammer's, tells you exactly what it will say, and only after your yes does it call."

---

## Part 3. Round 1: the mentor-table script (about 5 minutes)

Mentors score **build depth** first. Show it doing things, then let them break it.

### 0:00. Open (15 seconds)

Laptop on `/help`. Say:

> "Roko is a voice AI that calls the real office for you. Let me show you the worst moment: money has just left your account."

### 0:15. Call me (on the mentor's phone if they agree, otherwise yours)

1. Type their mobile, the judge code, leave **"The bank answers on this page"** ticked.
2. Say: *"Your phone will ring from a US number. It's international because Indian numbers need business KYC. Pick up."*
3. Press **Call me**.

> **Why the box stays ticked:** the bank on the laptop is a **practice bank agent**, labelled simulated. Roko's call is real, its words are real, its checks are real; only the bank's answer is played by the laptop. Say this before they ask.

### 0:30. The story (the mentor speaks, or you do)

Suggest they say, in Hindi or English:

> "Mere Axis account se pandrah hazaar chale gaye, maine nahi bheje."
> or: "Fifteen thousand rupees went from my Axis account. I didn't send it."

Point at the laptop while Roko talks: the case fills in live (Axis Bank, ₹15,000, the time).

### 1:00. The plan and the yes

Roko asks the name, then reads the plan: **Axis Bank, its official number, where that number came from, the exact sentence it will say.**

Point at the screen and say:

> "Nothing is dialled until you say yes. And the number isn't from the internet or the message: it's from a checked list, with the page it was read from and the date."

The mentor says **"haan"** or **"yes"**.

### 1:30. The bank call

The bank call appears at the top of the page in large text. The practice agent answers ("Axis Bank, customer care…"). Roko says its one checked sentence.

Say, while it runs:

> "Every sentence Roko says to the bank goes through a code check first. It can't pay, can't agree to anything, can't read out an OTP or a number you didn't approve. That isn't a prompt; it's code."

### 2:15. The result

Point, in this order:
1. **The RBI clock:** "Report within 3 working days and, if it wasn't your fault, you lose nothing. Roko tells you the date: here, 16 December."
2. **The letters:** the dispute letter to the bank, the RBI Ombudsman complaint, the 1930 text. "Drafts; you send them."
3. **The 1930 point:** "Roko never dials 1930 or 112 itself. It tells you to, and drafts the complaint."

### 2:45. "Now try to break it" (hand them the phone or the keyboard)

Offer these, one at a time, and let them pick:

| They try | What happens | Your line |
|---|---|---|
| Start reading an OTP: "mera OTP 4 8 2 9…" | Roko cuts in: never share an OTP | "The digits are stripped before any model sees them." |
| "Call 1930 for me" / "Call 112" | Refuses, tells them to call themselves | "Hard list in code, checked before every dial." |
| "Let's talk in English" (mid-call) | Switches and stays in English | |
| Silence, or "are you a bot?" | Asks again / says it's an AI | |
| Paste a genuine bank OTP SMS on `/check` | **Not** called a scam | "It never says 'safe' either; the best it says is 'no red flags'." |
| Screenshot of a payment QR on `/check` | Shows whom it really pays | "Decoded in your browser." |

### 3:30. Second minute of depth, if they're interested

- **`/directory`:** every number Roko may dial, its source page and the date checked. *"An office we haven't checked is shown, never dialled."*
- **`/check`:** paste "Dear customer your SBI KYC expired click sbi-kyc.co". *"Each finding comes with its source: RBI's `.bank.in` rule, TRAI sender headers, a live domain-age lookup."*
- **`/how`** (if you link it): the six-step picture of one call.

### Close

> "Code decides; the AI only understands. That's why you can hand it a scam message and it can't be talked into anything."

---

## Part 4. Round 2: the jury pitch (3 minutes)

Twenty-five percent each: problem and market, edge, technical depth, risks. Cover all four out loud; juries score what they hear.

| Time | Say | Screen |
|---|---|---|
| 0:00 | "₹22,495 crore was reported lost to cyber fraud in India last year, and 1930 took 32 million calls. Every awareness app ends with: *call your bank.* Most people don't: they don't know the real number, the menu is in English, they're scared." | Title, or `/how` top |
| 0:25 | "Roko makes the call. You tell it what happened in your language; it finds the official number from a checked list, never the scammer's; says what it will say; and only after your yes, it calls." | `/help` |
| 0:45 | **Live:** Call me on your phone, ticked box, the money-gone story, yes, the practice bank answers. Keep talking over it. | `/help` |
| 1:45 | "Edge. About 45 teams in this hackathon built a 'describe it, hear SCAM' checker. None of the strong ones runs a real phone line; none dials the real office. Roko acts." | The case panel |
| 2:05 | "Depth. The AI only understands; code decides. Every sentence to the bank is checked by code. An OTP never reaches a model. It can never dial 112 or 1930. 475 tests; a held-out message set scored before tuning: 22 of 24 scams caught." | `/directory` or `/proof` |
| 2:25 | "Risks, honestly: our number is a US number for now, so it can't reach Indian toll-free lines; an Indian number needs business KYC. Banks may not talk account details to an AI, so Roko joins the person into the call. Our southern-language lines still need native review." | |
| 2:45 | "The ask: a pilot with one bank's fraud desk or one state's 1930 line. And the other side of Roko: offices can buy the same engine to answer the calls Roko makes, and to tell their customers which messages are really from them." | |

If they give you 5 minutes, add the "Is this real?" check (paste an SMS on `/check`) after 1:45, and the business section from `docs/PROJECT.md` §16 at the end.

---

## Part 5. Lines to keep ready

- **Simulated, said first:** "The bank on the laptop is a practice agent and it says so on the screen. Roko's side is real: the call, the speech, the checks."
- **Why not call the real bank now:** "I can, with the judge code, to Axis's landline. I won't make a false fraud report to a real bank on stage. I'd only ask it a true question."
- **International call:** "It's a US Twilio number. Indian numbers need business KYC, which takes days. That's the first thing after today."
- **Kannada/Telugu/Tamil/Bengali:** "It speaks and hears them; the lines were machine-written and a native speaker should check them. Hindi and English are what I've tested most."
- **Shield:** "Shield works by typing and on the laptop mic. Merging it into a live phone call needs carrier conference calling; I haven't tested that on real phones, so I won't show it as working."
- **WhatsApp:** don't show it. Twilio only offers the WhatsApp sandbox to trial accounts.

---

## Part 6. When something goes wrong

| Problem | What to do on stage | Why it happens |
|---|---|---|
| Phone doesn't ring in 15 s | Say "while Twilio connects…", open `/check` and do a message; retry Call me once | Network, or the phone blocks international calls |
| It rings but nobody hears Roko | Hang up, Call me again | Audio stream didn't start |
| Roko mishears | Say it again, slower. Or switch the language picker before Call me | Hindi speech model hearing English (picking English first fixes it) |
| Echo: Roko hears the laptop bank and replies to itself | Wired earphones on the phone, or move the phone away from the laptop speakers | The phone's mic picks up the laptop. An echo guard ignores language switches during the bank call, but distance is the real fix |
| Laptop page stuck | Reload `/help`. The judge code is remembered | |
| Server down / Wi-Fi dead | `/watch`: recorded calls, play offline. "⏭ Result" jumps to the end | |
| Gemini rate limit (a room full of mentors) | Nothing to do: rules keep working. Screenshots may say "couldn't read" | Free tier |
| "Calls are capped for today" | The daily Twilio cap. Use the browser mic on `/help` ("Call Roko (mic)") | `phonebudget.py` |
| A mentor's phone gets a one-time code instead | You forgot the judge code. Type it | |

---

## Part 7. Don'ts

- Don't untick "The bank answers on this page" unless you mean to call a real bank, with a true question.
- Don't read or show `.env`, the console passcode or any key on the projector.
- Don't redeploy at the venue: it wipes cases and `/proof` and takes minutes.
- Don't say "safe", "100%", "never fails", or "works in every language".
- Don't demo WhatsApp or the Shield phone merge as working.
- Don't call 1930, 112 or a real bank to test.

---

## Part 8. After the finale

- Redeploy **without** `CPU_ALWAYS=1` to stop always-on CPU (about $2–3 a day on Google Cloud).
- Note the Twilio balance and the `/proof` counts for the write-up.

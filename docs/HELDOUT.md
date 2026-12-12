# Held-out scores: the message checker

Rules only (no live lookups, no model), so anyone can reproduce them: `cd api && python scripts/heldout.py`.
Each set was written before it was run, and its **first run is the score that counts**. After that, its misses were
fixed and the set became a regression test (`tests/test_check_corpus.py`), so it's no longer held out.

| Set | Written | First run (the held-out score) | After fixing its misses |
| --- | --- | --- | --- |
| 1: 30 scams, 30 genuine, 6 languages | 12 Dec, rules frozen | Scams flagged **22/30** (19 red). False alarms **0/30**. | 30/30, 0/30 |
| 2: 24 scams, 16 genuine, 6 languages, incl. genuine messages built to trip the new rules | 12 Dec, after set 1's fixes | Scams caught **22/24**. False alarms **2/16**. | 24/24, 0/16 |

**What the misses taught.**
- Set 1 found scams the rules had no pattern for: "new number, send money", "sent to you by mistake", fees for loans and jobs (not only prizes), "share the code sent to your phone", crypto "guaranteed returns", Hinglish "UPI PIN daaliye, cashback milega", and lookalike links for WhatsApp, Apple and Netflix.
- Set 2 showed that the new pay-first rule fired on genuine messages that say "**no** fee is charged". It now respects that. It also found a Marathi fee word and "power will be cut at 10 pm".

**The honest number to quote:** on the latest unseen set, 22 of 24 scams caught and 2 of 16 genuine messages wrongly flagged, both fixed since. The next unseen set is the next real score.

Simulated parts: none. These are the same rules the live `/api/check` runs, before its live lookups.

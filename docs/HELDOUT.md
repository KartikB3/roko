# Held-out score: the message checker

Run on 12 Dec 2026, once, with rules only (no live lookups, no model). The 60 messages were written after the
rules were frozen and never used to tune them; they're in `api/scripts/heldout.py`. Misses are listed, not fixed here.

| | Result |
| --- | --- |
| Scams called **scam** (red) | 19 of 30 |
| Scams flagged at all (red or amber) | 22 of 30 |
| Genuine messages called **scam** (false alarm) | 0 of 30 |
| Genuine messages marked suspicious (amber) | 0 of 30 |

## Scams not called scam

- need_more: Your Bajaj Finserv loan of Rs 5,00,000 is pre-approved. Pay processing fee Rs 2,350 to UPI loanhelp@okaxis to disburse
- no_red_flags: Hello beta, Papa here, new number. Phone got stolen, send Rs 15,000 on this GPay number urgently, will explain later
- need_more: Earn Rs 2 lakh/month with crypto trading. Join our VIP Telegram group, guaranteed 300% returns, limited seats
- need_more: Dear user, your Paytm wallet is suspended. Share the 6-digit code sent to your phone with our agent to reactivate
- need_more: Congratulations! Your mobile number won a Tata Safari in the Tata lucky draw. Pay GST Rs 12,500 to claim
- suspicious: Your gas connection will be cut tonight. Bill not updated. Call officer Sharma at 9090807060 immediately
- suspicious: Sir aapka PAN card band ho jayega aaj, link pe click karke update kar lo https://pan-update-nsdl.xyz
- need_more: Aapko 1 rupaye ka verification payment karna hai, QR scan karke UPI PIN daaliye, phir 5000 cashback milega
- no_red_flags: Bhai maine galti se aapke account mein 20,000 bhej diye, please wapas kar do, ye mera number hai 9123987654
- suspicious: Your WhatsApp will be banned in 24 hours for policy violation. Verify here: https://whatsapp-verify-account.net
- no_red_flags: Apple ID locked. Unusual sign-in detected. Unlock now at http://apple-id-unlock-support.com

## Genuine messages not marked clear

- none

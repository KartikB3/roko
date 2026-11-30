# Costs

Prices checked on 30 November 2026, at ₹95 to the dollar.

| Item | Price | Notes |
|---|---|---|
| Twilio US local number | $1.15 a month | Toll-free numbers reject callers from outside +1 |
| Twilio incoming call and audio stream | $0.0085 + $0.004 a minute | Trial accounts play a notice and cap calls at 10 minutes |
| Gemini 3.1 Flash-Lite (speech-to-text) | $0.50 per million audio tokens in, $1.50 out | 32 tokens per second of audio: about ₹5.5 an hour |
| Google Cloud Speech-to-Text | $0.016 a minute after 60 free minutes | Last fallback only |
| Claude Haiku 5.5 | $0.10 in, $0.50 out per million tokens | Short prompts, one call per turn |
| Chirp 3 HD voices | $30 per million characters | First million each month free; fixed lines are cached |
| WaveNet voices | $4 per million characters | Fallback voice |
| Cloud Run | Free tier, then per use | About $4.50 to keep one instance warm through judging |
| Vercel Hobby | Free | Serves the web app and the replays |

## Per call

A 4-minute call: the caller speaks about 2 minutes, Roko about 1.5 minutes (about 1,300 characters), 12 turns.

| Cost per call | Prototype phone | Browser | Production in India |
|---|---|---|---|
| Phone line | ₹4.75 | ₹0 | ₹1.52 (an Indian provider at ₹0.38 a minute) |
| Speech-to-text | ₹0.26 | ₹0.26 | ₹0.26 |
| Understanding | ₹0.25 | ₹0.25 | ₹0.25 |
| Voice | ₹3.70 | ₹3.70 | ₹1.50 (fixed lines reused) |
| SMS | simulated | simulated | ₹0.36 |
| Total | about ₹9 | about ₹4.50 | ₹2.4–6 |

## At national scale

1930 logged 32.4 million calls in 2025. At ₹2.4–6.1 a call, Roko would cost ₹8–20 crore a year, under 0.1% of the ₹22,495 crore reported lost. Holding just 0.1% more of the money lost would pay for every call. The low end assumes Roko plugs into the states' own 1930 lines instead of buying minutes.

## Guards on the public demo

- 3 live calls per visitor per day (by IP and browser), and a $5 daily spend cap tracked per provider call. Past either, the live page offers replays.
- Hard caps per provider, in total: Anthropic $2, Gemini $3, Google Cloud voice and speech $5 (`ANTHROPIC_CAP_USD`, `GEMINI_CAP_USD`, `GOOGLE_CLOUD_CAP_USD`). Past one, Roko stops calling that provider and falls back: Haiku → Gemini → rules, browser speech for web calls, and the phone line declines new calls. Voice spend is counted at list price, so the free first million Chirp 3 HD characters make the real bill lower. The totals restart when Cloud Run redeploys, so each provider's own console limit is the backstop.
- Calls end politely at 6 minutes.
- The phone number stays private until the Round 3 finale.

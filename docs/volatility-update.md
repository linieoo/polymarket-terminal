# Update: BTC volatility and how it affects the bots

A follow-up to `models-for-review.md`. It covers what happened on 19 Dec and
what the data says about volatility, from **17 Dec 16:12 UTC to 19 Dec
19:00 UTC (about 51 hours)**. Everything is still paper trading on the live
order book.

**How volatility is measured here.** We use **s300**: BTC's realised
volatility over the last 5 minutes, per √second, from the one-second price
tape. It's the number the model uses for σ.
- About 3e-5 is a very quiet market: BTC moves roughly $50–100 in 5 minutes.
- 1e-4 is a busy one.
- For reference, the median hour was about 6e-5 on 17–18 Dec, but only
  3.4–4.0e-5 on 19 Dec from 09:00 to 17:00 UTC. That was the quietest
  stretch in our data.

The raw tables (every buy with its s300, every bot window, the hourly
table) are on the `analysis-data` branch under `analysis/1219-vol/`, with
the script that made them.

---

## 1. What happened on 19 Dec

From 09:00 UTC almost every model-based bot lost, all in the same hours.
We checked and ruled out our setup:

- **Data feed:** it got *faster* through the day. The 90th-percentile delay
  fell from 0.4 s in the morning to 0.03 s in the afternoon. There were no
  data gaps or dropped connections, and server load was normal.
- **Fills:** 98–100% of the wanted size filled, at slightly *better* than
  the ask on average.
- **Price source:** our price to beat matched Polymarket's every window,
  and our final average matched the official one within $2.
- **Our changes:** the only change that day was a fix for the c3 pair bots.

**Is it the server or Cloudflare?** No. We checked this against
independent sources at 19:00–20:00 UTC:

- **Official results.** There were 34 windows since 09:00 where a "safe"
  bot (s1, s2, s3, l1, l1b, l2, l3) lost. We checked all of them against
  Polymarket's own result. The winner matched in **34 of 34**. The price to
  beat and the final price also matched to the cent.
- **Other traders were fooled too.** In most losing windows the market
  itself flipped. Some examples:
  - 15:40 UTC: l1, l3 and l1b bought Up at 99c. Within 15 s the ask was
    49c, and within 30 s it was 0.1c.
  - 12:50 and 13:40: our side went from 88–89c to 6–8c in 15 s.

  So everyone had our side as the clear favourite until BTC turned.
- **The unluckiest loss.** At 15:00–15:05, Up won by **3 cents** of BTC
  ($47,273.86 against $47,273.83). All seven safe bots had Down. Our own
  price estimate also said Down (by $0.94).
- **Our live order book matches Polymarket's.** We compared it with
  Polymarket's own book three times. It matched the top 3 prices on both
  sides, except once when the market moved two ticks between the two
  reads.
- **The server was healthy:**
  - data delay 11–15 ms;
  - the bots' clock within 0.1–0.9 s of real time;
  - no dropped connections and no data gaps;
  - CPU steal 0–2% and no memory pressure;
  - the system clock within 0.03 ms of true time;
  - no restarts other than our two planned ones (09:12 and 15:47).

**The safe bots really did lose more often today:**
- s1 lost 6% of windows (9 of 139) from 18 Dec 17:00 to 19 Dec 09:00, and
  18% (16 of 87) from 09:00 to 19:00.
- l1b lost 0 of 76, then 2 of 50 (both in the 15:00 hour).

What did change was the market. BTC's volatility fell to the lowest level
in our data, with hourly ranges of $140–300. The side leading 4 minutes
before the close won only 50–58% of 5m windows, close to a coin flip.

Net P&L per bot from 09:00 to 19:00 UTC:

| bot | net | | bot | net |
|---|---|---|---|---|
| a1 | −$1,122 | | s3 | −$131 |
| a1ff | −$779 | | s2 | −$124 |
| a1fav | −$749 | | s1 | −$103 |
| a1fq | −$555 | | l1b | −$180 (two losses at 15h, −$289 together) |
| m1 | −$509 | | l1 | −$58 |
| a1fe | −$495 | | l3 / l2 | −$15 / $0 |
| m1one | −$384 | | a1fv8 / a1fv10 | −$26 / +$6 (sat out almost all day) |
| a1feq | −$300 | | c3r / c3b / c3h | +$106 / +$109 / +$145 (after the fix) |

At 18:00 UTC, after a busier 17:00 (s300 6.4e-5, $636 range), the a1
family recovered about +$240 each.

---

## 2. a1fav's results by volatility at the moment of each buy

All 1,891 of a1fav's buys from 17 Dec 16:12 UTC on:
- **Return per buy** is per $1 staked, after the fee, on the ask at
  decision time.
- **Net** is an estimate from each buy's size.

| s300 at the buy | buys | won | avg ask | model q | return / buy | net (est.) |
|---|---|---|---|---|---|---|
| < 3e-5 | 48 | 54% | 0.632 | 0.686 | −21.2% | −$167 |
| 3–4e-5 | 274 | 67% | 0.635 | 0.690 | +3.1% | +$174 |
| 4–5e-5 | 400 | 62% | 0.629 | 0.683 | −3.6% | −$239 |
| 5–6.5e-5 | 406 | 64% | 0.645 | 0.698 | −3.1% | −$285 |
| 6.5–8e-5 | 296 | 67% | 0.660 | 0.712 | −0.1% | +$34 |
| 8e-5–1e-4 | 224 | 63% | 0.668 | 0.718 | −9.6% | −$382 |
| **≥ 1e-4** | **243** | **77%** | 0.646 | 0.695 | **+17.9%** | **+$893** |

**Reading it:**
- **Almost all of a1fav's profit comes from busy markets (s300 ≥ 1e-4).**
  There it wins 77% while paying 65c, and the model is actually
  *under*-confident (q 0.695).
- **Below 1e-4 it roughly breaks even or loses.** Combined: 1,648 buys,
  −3.1% each.
- **The very quiet market (< 3e-5) is the worst**, at 54% won.
- **8e-5–1e-4 is not good either** (−9.6%). The line sits at 1e-4, not
  8e-5. That favours **a1fv10 over a1fv8**.

**Does it hold out of sample?** Split at 19 Dec 09:00 UTC:

| s300 | before: buys | won | return | after: buys | won | return |
|---|---|---|---|---|---|---|
| < 3e-5 | 21 | 71% | +0.6% | 27 | 41% | −38.2% |
| 3–4e-5 | 95 | 74% | +14.7% | 179 | 63% | −3.1% |
| 4–5e-5 | 293 | 63% | −0.9% | 107 | 60% | −10.9% |
| 5–6.5e-5 | 371 | 64% | −2.5% | 35 | 60% | −9.7% |
| 6.5–8e-5 | 282 | 67% | +0.7% | 14 | 57% | −17.0% |
| 8e-5–1e-4 | 221 | 64% | −8.3% | 3 | 0% | — |
| ≥ 1e-4 | 238 | 78% | +18.7% | 5 | 60% | — |

- The quiet buckets went from about break-even to clearly negative after
  09:00. That fits the picture: quiet markets don't pay.
- There were almost no busy-market buys after 09:00 (5). So the good part,
  "≥ 1e-4 pays", **hasn't been tested out of sample yet**. It needs a
  volatile day.
- The 3–4e-5 bucket was +14.7% before 09:00 on 95 buys. That looks like
  luck, not a pattern.

## 3. Is the model badly calibrated when it's quiet?

Model probability (q) against what actually happened, for a1fav's buys,
split into thirds by s300:

| q band | quiet third (< 4.8e-5) | middle third | busy third (> 7.0e-5) |
|---|---|---|---|
| 0.5–0.6 | q 0.574, won 40% | q 0.575, won 40% | q 0.572, won 45% |
| 0.6–0.7 | q 0.649, won 62% | q 0.651, won 62% | q 0.646, won 66% |
| 0.7–0.8 | q 0.743, won 74% | q 0.744, won 74% | q 0.753, won 69% |
| 0.8–1.0 | q 0.840, won 87% | q 0.834, won 74% | q 0.831, won 86% |

- The model isn't much worse in quiet markets on average. It's
  overconfident in the **0.5–0.6 band** in all three (wins 40–45%), and
  close to right above 0.6.
- So the trouble isn't simply a too-small σ. a1fav's edge is thin by
  design: it buys about 3c under the model, and the model is only right to
  within a few cents. That edge comes out positive only when BTC moves
  enough to carry the favourite home, which is the busy third.
- This is also why **a1fs5** (σ never below 5e-5) hasn't helped so far:
  −$91 from 15:47 to 19:00. It makes the model a bit less sure, but it
  still buys in quiet markets.

## 4. The other bots by volatility (return per buy, after fee)

| s300 | a1 | s1 | s3 | l1b |
|---|---|---|---|---|
| < 3e-5 | −28.7% (59) | −5.6% (12) | −15.4% (15) | +3.0% (5) |
| 3–4e-5 | −9.3% (279) | +2.7% (73) | +3.1% (88) | −0.4% (46) |
| 4–5e-5 | −2.1% (428) | +1.2% (57) | −6.7% (64) | −1.8% (33) |
| 5–6.5e-5 | −3.0% (471) | +1.6% (60) | +8.2% (65) | +1.0% (24) |
| 6.5–8e-5 | +3.8% (329) | +12.5% (24) | +2.9% (32) | +1.4% (12) |
| 8e-5–1e-4 | −7.0% (253) | +8.5% (16) | +8.8% (26) | +1.2% (9) |
| ≥ 1e-4 | +6.4% (312) | +2.4% (21) | +9.4% (24) | +1.0% (3) |

(Buy counts in brackets.)

- **a1** looks like a1fav, but weaker everywhere: it only profits at 6.5e-5
  and up.
- **The late bots (s1, s3) depend much less on volatility.** They are
  positive in most buckets and only clearly negative in the very quiet one
  (< 3e-5).
- **l1b** loses only through its rare big misses, and its one big miss was
  at 4–5e-5.
- **The makers** (m1, m1one) by window: positive only at ≥ 1e-4 (+$3.85
  and +$4.55 a window), negative everywhere else.

## 5. The volatility-gated bots (since 19 Dec 07:52 UTC)

| bot | rule | result |
|---|---|---|
| a1fv8 | trade only while s300 ≥ 8e-5 | 4 windows, −$26 |
| a1fv10 | trade only while s300 ≥ 1e-4 | 2 windows, +$6 |
| a1fs5 | σ never below 5e-5 (from 15:47) | 32 windows, −$91 |

- Out of 135 five-minute windows since 07:52, s300 reached 8e-5 in only 15
  and 1e-4 in only 9.
- The gates mostly kept the bots out of a bad day, which was the point.
- Their real test is a volatile day, to see whether a1fav's +18% per buy at
  ≥ 1e-4 holds.

Over the whole period, a1fav's buys at s300 ≥ 1e-4 made about **+$893 on
243 buys**. All its other buys made about **−$865 on 1,648 buys**. If that
holds, **a1fv10 is a1fav minus the losing part**.

## 6. Current state (19 Dec 19:00 UTC)

- 29 bots running. Server load about 1.7–2.3, 1.4 GB of 3.9 GB RAM in use.
  Data delay 22–29 ms at the 90th percentile.
- The c3 pair bots work since their fix: +$106 to +$145 each in the 15:00
  hour, and no stranded single legs. That is a handful of pairs, mostly
  ones where BTC ended between the two prices to beat so both legs paid; a
  small sample.

## 7. What we take from it

1. **Volatility is the main thing that decides whether a1fav wins.**
   Time-of-day and trend/chop filters didn't hold up; volatility is the
   one pattern that is consistent across bots and both halves of the data
   so far. Whether the 07–11 UTC losses are just quiet hours hasn't been
   checked hour by hour yet.
2. **The threshold is about 1e-4, not 8e-5.** The 8e-5–1e-4 band lost.
3. **This is in-sample until a volatile day confirms it.** The ≥ 1e-4 edge
   comes almost entirely from 17–18 Dec.
4. **The late bots are the steadiest across volatility levels**, but they
   are not immune. On the quiet 19 Dec, s1's loss rate tripled (6% to 18%),
   because small leads flip more often when they pay 80–95c to win 5–20c.
5. **Making the model less confident (a1fs5) is not enough.** In quiet
   markets the fix is to not trade.

**Questions for a second opinion:**
- Is s300 the right measure, or would a longer-horizon measure (1 h range,
  implied volatility from the book) warn earlier?
- Would you size by volatility instead of gating on it: small in quiet
  markets, full size above 1e-4?

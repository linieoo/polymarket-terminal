# 21 Dec 2026 audit: study scripts and results

Data: branch `audit-data` (audit2/ telemetry, prices, real trades; audit3/ order-book tapes; alts/ other coins).
`study/pxlib.py`, `study/tapes.py`, `study/fair01.py` are the helpers; the rest are one-off studies (they expect the data under
/home/user/audit/d and intermediate pickles next to them, so read them as a record of the method, not as a package).

| Question | Script | Result |
|---|---|---|
| Is the model's spread right? | vol1, fit3, v2a, codecheck | No: 1.4-2.7 times too small. Fixed with `vol_model` 2 |
| Safe rule: z >= 2, 90-99c, 20-120 s left | lock1-4, cmp, bt_all | 481 windows with a fresh book, 0 lost, +1.2% a buy |
| Safe rule with price bands (g5, g6) | bands, cmp, bandtape, bt_all | 20-120 s: 573 windows, 4 lost, +1.7%; 10-240 s: 715, 11 lost, +1.7%. On 210 windows of recorded books with exact delays: +2.2% (113 buys, 0 lost) and +2.0% (147 buys, 2 lost) |
| Early exit | fx, stop1-5, bandtape | z < -0.5 for 3 s: sells only true losers, a loss costs about 75%; without the wait it sold winners |
| Are paper fills realistic? | stale1 | 20,693 paper buys against real trades in the same second: 0.2-0.9c better than real at that moment, 0.2c worse a second later |
| Does an old quote explain the a1 losses? | stale2 | No pattern by quote age |
| Mid-window value buys | paid2-4, fresh1 | The big edges sit on frozen quotes; real takers paid 0.90 where the quote said 0.81 |
| Order-book imbalance | imb, mkimb, pred1-3 | Predicts 2.5-5c within 2 s, but nothing is left after the 110-145 ms |
| Mid-range makers | esim2, mkr, mk1 | -3 to -5c a share |
| Bids on a decided winner | lockmk, lm_all | +2.6c a share on a third of the windows, but a wrong window fills completely: about zero |
| Pre-open buys | preopen, pretest | Already priced (correlation .88) |
| 5m + 15m pairs (c3 bots) | c3e, pair2 | 299 windows: the pair's price already holds the chance of the band (model and real rate agree). Cost below $1 comes up in 15 windows, about 1c each. The bots' profit is one window (19 Dec 15:30 UTC) |
| f4e | f4b | With fresh books 22 windows, +5% (t 0.6); at real prices about zero. 4-6 bp thresholds flip sign: small sample |
| 13k real traders | wal-wal7 | Winning does not persist, except buyers of nearly decided windows |

## Added 22:10 UTC

| Question | Script | Result |
|---|---|---|
| Waiting until the certainty has lasted 3 s | persist-persist3, bh_all | Wrong windows fall by a third to a half in every stretch of the week, also in 14-17 Dec (never used for the rules): z >= 2 0.91% -> 0.40% |
| ETH, SOL, XRP (17-21 Dec, prices really paid 1-3 s later) | altz, altz2 | The volatility formula fits them as it is (error/sd 0.85-0.99). Banded rule: ETH +1.0% a buy (t 1.6), SOL +0.6% (t 0.9), XRP +0.4% (t 0.6), BTC measured the same way +1.3% (t 2.2). Only 11-46 dollars changed hands in those seconds |
| 90 days of BTC seconds (Binance S3 bucket, `getbin.py`) | b90, b90s, b90f, b90m, b90r, b90fl | 25,900 windows. The leader at z >= 2 is wrong 1.96% of the time over 90 days, 1.17% in the last week (this Binance stand-in is about twice as strict as the real Chainlink setup: 0.57% there). US open 9:30-10:00 New York: 2.1-2.4 times as often. Under 3 bp a minute: twice as often, a floor of 3 bp fixes it. Extra volatility inputs (24 h, 30 min, trend, jumps) do not forecast better on the other half. No trend or reversion inside a window |
| Final rules on 353 recorded windows (32 hours, exact delay) | bu_all | g6 without the US open 226 buys, 2 lost, +2.3%; up to 98c (g8) 185, 2 lost, +2.7%; with 3 s of waiting (g7) 97, 1 lost, +2.1%; $250 +2.2%, $1,000 +2.0% (g6) |

## Added 22:30 UTC

| Question | Script | Result |
|---|---|---|
| The final bots on all 42 recorded hours (463 windows, 15-21 Dec, exact delay, floor 4e-5, US open left out). Ten of the hours (15 Dec, 17 Dec evening) had never been looked at; hour 15 Dec 13 was recorded because a buy lost there and is left out of the averages | fin_all, fin_sum, fin_los | g1 209 buys, 1 lost, +0.9%; g2 259, 2, +0.8%; g6 297, 4, +2.05% (90% range +0.9 to +3.0); g8 252, 4, +2.3% (+1.1 to +3.5); g8b +2.3%; g7 136, 2, +1.8% (-0.1 to +3.2); g8 at $1,000 +2.4%. The ten new hours alone: about zero (g8 73 buys, 3 lost) |
| Selling when the market price falls (our side's bid <= X) instead of waiting for the model | stop_all, stop2_all | The model exit sells at about 5 cents (a wrong buy costs 89%). A stop at 50-55 cents, at once: 55%, 3 of 253 right buys sold too, same average (+2.0%), spread of results 20% smaller. Waiting 0.5 s loses most of it. With a looser rule (z >= 1.25, 23 wrong) the stop costs 0.2-0.4% a buy, within noise |
| Price bands on 15-minute windows (299 windows) | m15 | 11 of 214 wrong, -2.0% a buy: no |
| The deployed bots at prices real takers paid 1-3 s after the signal, 14-21 Dec (1,911 windows, US open left out, a loss counted as 89%) | real_all | g1 814 buys, 5 wrong, +0.74% (t 3.0); g2 1,006, 7, +0.75% (3.1); g6 1,295, 37, +1.08% (2.5); g8 1,104, 37, +1.19% (2.3); g7 719, 19, +1.47% (2.6), every day positive. 14-17 Dec alone, never used for the rules: +0.61, +0.66, +0.71, +0.78, +1.69% |

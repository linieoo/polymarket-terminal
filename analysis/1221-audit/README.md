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

# 31 December: what paper still flatters (four points of the friend's AI)
Data: audit-data `live1230/`, `live1231/`, `live1231b/`; `races.pkl`, `fills.pkl` of `analysis/1231-harsher`; `all.pkl`, `buys.pkl` of the usual cut.
- `half.py`, `halfv.py`: only half of each offer. Fast orders since 26 December: h9 +$198 (all +$181), h10 +$364 (+$362), h11 +$294 (+$300), g8b +$2,371 (+$2,506), h3b +$886 (+$1,771). v4b's $200 bets shrink by a third at the same return.
- Of 5,112 fast orders 984 got nothing (905 of them had seen an offer that was gone on arrival), 262 only a part.
- `sells.py`: sales (and buys) at a price the bot had just taken in the same market; writes `slowfills.pkl`, `allfills.pkl`. `deplete3.py`: the same against the recorded best prices, with bids and offers that stay taken (needs `tape_all.pkl` from `deplete.py`). `others.py kalshi temps ...`: the other services.
- v26: 1,178 of 2,484 sales, $3,725 of $18,484, worth +$139 against our fair price and +$315 against the result. v8w: 793 of 1,471, +$49, -$87. v14: 110 of 245, +$24, -$76. Longest row: v26, 29 December 22:34 UTC, 30 times five shares at 26c in 28 seconds.
- `twice.py`, `deplete2.py`: buys. v4b none (one buy a market), v26 up to 14 % of its money, 3 % of what the tape can check.
- One order, two names: 249 sales of v26 came with a buy of the other side at one dollar less the price within two minutes.
- Fixed in the repo with `src/polysim/taken.py` (8fe258e).

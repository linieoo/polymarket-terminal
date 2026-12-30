# Review of all bots (30 December 2026)

linie, after a bad morning: "check the bots now ... promising ones stay, completely losing ones go ... maybe fair price gap could affect sizing of the position?" Data: branch `audit-data`, `live1230/` (cut by `cut1230.py`, `batch2.py`) and `live1230b/`.
Findings: main, `docs/strategies.md` "The bet follows the gap", `docs/slow-markets.md` "The other coins with a bet that follows the gap", `docs/experts.md` "Three days on real books", `docs/rewards.md` "Four days later".

- **h bots, the gap**: `hgap.py`, `hprice.py`, `hsize3.py`, `hsize4.py`, `hjump.py` (past trades by gap, bet sizes), `hbooks.py` (our fair price once more on the recorded books, one row per look), `hsim.py`, `hsim2.py` (h3b, h10, h11 on them look by look),
  `hhedge.py`, `hlive.py` (our real buys by gap and minute), `hearly.py` (the first minutes of an hour), `hcoins.py`, `htape.py` (Ether, Solana, XRP). `realh.py BOTS`: the real code of `LockTaker` with the settings of the example file on the recorded books, checks the plan (stakes, additions, one side). `hstale.py`, `hbase.py`, `hband.py`: is a gap real or is our own price late?
- **v bots**: `vcut.py BOTS`, `vband.py`, `vage.py`, `vgrow.py`, `vport.py`; `real38.py SETS.json` runs the real code of `SlowBot` on the books of 22 to 30 December.
- **others**: `rday.py` (reward bots by day), `tcut.py` (tweets, Kalshi, temperatures, small questions, experts by event), `tpace.py` (Elon's pace), `exp30.py` to `exp33.py` (experts: what the offers are after their buys).
- **the ten best bots** (asked for on 30 December, 10:25 AM New York; doc "Our ten best bots"): `top_now.py MIN` (every running bot from `page.py`'s file: total, last 24 h, deepest fall), `top_ten.py` (bets, separate ends, luck, wins and losses of the candidates), `top_best.py` (without the best end), `top_days.py BOTS` (day by day), `top_ex.py N BOTS` (last trades), `top_chart.py` (rows of the doc's figure). Data: audit-data `live1230d/`.
- **server**: `check1230.py HOURS` (what the new bots do, next to the ones they come from; calls `after.py` and `flat.py`).

"Hedged" = the result without the coin's own move after the buy. Strict = that move counted from the look 10 s after the buy: when our price is late, the market already knows the move, and the plain hedge credits us with it. Traps: everything that ends at the same time is one bet, four coins or not; positions still open at the end of a run count as lost in `load.py`'s `pnl` (leave out `open`); past trades only hold offers that somebody wanted.

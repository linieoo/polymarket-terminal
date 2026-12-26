# Every trade of every bot (26 December 2026)

linie: "come through each and every bot's trade and find when they lost and won ... find the pattern and mistakes". Data: branch `audit-data`, `alltrades1226/` (cut on the server by `cutall.py`,
`batch2.py`). Findings: main, `docs/strategies.md` and `docs/slow-markets.md`, "Every trade of five days".

Order: `load.py FOLDER` (one row per buy, one per position), `fastbuys.py`, `slowtape.py`, `results.py`, `entries.py`, `slowlater.py`, then

- **bot by bot**: `perbot.py`, `hlist.py` (every window of one fast bot), `cut.py` (by price, side, coin, hour), `cross.py`, `hedge.py`, `volhours.py` (who wins when the others lose), `twice.py`, `sales.py` (what a share was worth after an early sale).
- **h bots**: `hcut.py`, `hdeep.py`, `later.py`, `later2.py`, `h_cells.py`, `h_size.py`, `h_size2.py`.
- **g bots**: `gdeep.py`, `gedge.py`, `glater.py`, `g_past.py`, `g_feat.py`, `g_f6.py`, `g_when.py`, `g_size.py`.
- **v bots**: `cells.py`, `cells2.py`, `past_cells.py`, `v8w_when.py`, `hedge_past.py`, `v12past*.py`; rules tried with `../1225-judge/realbot25.py` and `sets-*.json`.
- **server, line, page**: `lag.py`, `lag2.py`, `breaks.py`, `pagecheck.py`.
- **tools for the server**: `botenv.py` (settings of any service: stop, copy, new, check against the example file), `restart.py` (restarts services at a quiet moment), `after.py` (balances, categories, refill marks and load after it). · `pauses.py` (how often our own program stands still, run by run)

Traps: h3b's gap from its limit is up to 1c too small (the limit is cut to the cent); a price 1 to 2 minutes after a g buy is biased by windows that end; `max_end_usd` counts each coin by itself.

Checked again before it went to linie (26 December, 8:55 AM): the link between h3b and the v bots is weak by the hour (-0.14 for the families, 0.0 for h3b and v8w) and only strong by the day (five days). `hedge.py OUTDIR h3b,v8w,...`,
`cross.py OUTDIR [24]`. h3b's three-minute numbers in the text pool h3 to h6 (`later.py OUTDIR '^h(3|3b|4|5|6)$' 1 3 5 10 20 30`, then `later2.py`).

Reward bots by kind of market (`rew.py`): war and AI markets kept next to nothing (+46, +83 of 8,507 fills' +5,426), but the 75 farmers' weeks before said the opposite about war, so it follows single surprises: no rule made of it.
The cheap side costs less than the dear one (bids at 10-20c -0.4c a share after 30 minutes, at 80-90c -2.6c).

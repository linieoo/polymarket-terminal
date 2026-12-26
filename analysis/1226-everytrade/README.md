# Every trade of every bot (26 December 2026)

linie: "come through each and every bot's trade and find when they lost and won ... find the pattern and mistakes". Data: branch `audit-data`, `alltrades1226/` (cut on the server by `cutall.py`,
`batch2.py`). Findings: main, `docs/strategies.md` and `docs/slow-markets.md`, "Every trade of five days".

Order: `load.py FOLDER` (one row per buy, one per position), `fastbuys.py`, `slowtape.py`, `results.py`, `entries.py`, `slowlater.py`, then

- **bot by bot**: `perbot.py`, `hlist.py` (every window of one fast bot), `cut.py` (by price, side, coin, hour), `cross.py`, `hedge.py`, `volhours.py` (who wins when the others lose), `twice.py`, `sales.py` (what a share was worth after an early sale).
- **h bots**: `hcut.py`, `hdeep.py`, `later.py`, `later2.py`, `h_cells.py`, `h_size.py`, `h_size2.py`.
- **g bots**: `gdeep.py`, `gedge.py`, `glater.py`, `g_past.py`, `g_feat.py`, `g_f6.py`, `g_when.py`, `g_size.py`.
- **v bots**: `cells.py`, `cells2.py`, `past_cells.py`, `v8w_when.py`, `hedge_past.py`, `v12past*.py`; rules tried with `../1225-judge/realbot25.py` and `sets-*.json`.
- **server, line, page**: `lag.py`, `lag2.py`, `breaks.py`, `pagecheck.py`.
- **tools for the server**: `botenv.py` (settings of any service: stop, copy, new, check against the example file), `restart.py` (restarts services at a quiet moment).

Traps: h3b's gap from its limit is up to 1c too small (the limit is cut to the cent); a price 1 to 2 minutes after a g buy is biased by windows that end; `max_end_usd` counts each coin by itself.

# Does Kalshi run ahead of Polymarket in other markets, too? (27 December 2026)

Result: polymarket-terminal `docs/twins.md`. Data: audit-data `leads1227/` (`lists`, `min1/` = first pairs with games, `hist/` = small questions back to August).

| Script | Does | Where |
|---|---|---|
| `bothlists.py` | lists all open events of both exchanges | server |
| `pair.py`, `sample.py` | pairs the same games and questions, picks a sample (`pairs1.json.gz`) | here |
| `pairmin.py` | Kalshi's minute prices and Polymarket's real trades of pairs | server |
| `twinhist.py` | the small questions back to August: lists, rules, pairs, then `pairmin.py` | server |
| `load.py` | reads both into one table | here |
| `lead1.py`, `money1.py` | games: who moves first, what following would bring (nothing) | here |
| `rain.py`, `strikes.py`, `small.py`, `twins.py` | first looks at rain, gas, ships, charts | here |
| `twinall.py [DELAY]` | every kind: each real trade next to Kalshi's price of DELAY seconds before (`all.pkl`), results of names (`res.pkl`) | here |
| `twineval.py`, `deep1.py`, `deep2.py`, `deep3.py`, `gas3.py` | dollars by kind, stake, side, price, time, halves, wallets; three ways to read gas ranges | here |
| `late.py` | how late may we come: old Kalshi prices, missed first offers | here |
| `samevalue.py` | do both exchanges settle on the same number? | here |
| `botrules.py` | the settings of the bots q1 to q7 on the past's real trades | here |
| `maker1.py` | resting orders around Kalshi's price (idea, not built) | here |
| `testhist.py`, `testhist2.py` | made-up answers to test `twinhist.py` | here |
| `twinlook.py`, `twinfirst.py`, `twinviews.py`, `deploy1227d.sh` | one look without bots, how the q bots are doing, how long cheap offers stay and what the buys were worth later, how it all was started | server, in ~/polymarket-terminal |

"Here" = the scripts expect `hist/` and `min1/` in the working directory.

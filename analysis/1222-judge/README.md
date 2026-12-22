# Judging the fast bots, 22 December 2026

- `judge.py`: every buy of 17 Dec 16:10 to 21 Dec 20:30 UTC (38,634, 45 bots) with its result held to the end, the mean result of random buys at the same second (+-3 s) and price (+-0.5c) of other windows, and the price 1/5/15/30 s later. `tab.py` prints one line per bot.
- `f4e.py` (our books, once a second), `f4e2.py` (recorded books of Aug-Dec, start price from Binance), `f4e3.py` (the same with the official price to beat), `ms100.py` (100 ms books since the switch, order delay and real depth), `f4v.py` (close variants on all three).
- Results: docs/strategies.md on main, "How a fast bot is judged". The inputs are too large for git.

# Following the experts in sport (started 27 December 2026)

Does the rule of the e bots (`analysis/1227-follow`, docs/experts.md on main) also hold for bets on games made hours before they start?

- `sportprobe.py` (server): one minute, what finished games look like and how far back the list of all buys goes.
- `sportfetch.py OUT` (server): all buys of $20 and more made before a game's start since 1 November, with wallets, and all buys in slow questions over $400,000 (to test e12).
- `sportload.py DIR`, `sportstudy.py DIR`: tables, then skill of every wallet (the e bots' measure, games only) and what following it pays, by skill and price limit, next to just anybody. Checked on made-up games with 30 known experts.
- `sport2.py` (first half against second half, by sport), `sport3.py` (longer records, followed), `sport4.py` (limit orders under a winner's price), `sport5.py` (are kinds of bets priced wrongly for everybody?), `bigslow.py` (questions over $400,000 as a data set for `../1227-follow/expreplay.py`).
- **Result: no bots.** Winners keep winning, but only about what the fee takes; followers and limit orders lose 2 to 3%. Numbers: docs/experts.md on main, "Sport: no".

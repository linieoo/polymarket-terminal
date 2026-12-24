# Why the slow bots lost on 23 December 2026 (record of 22 Dec 04:33 to 24 Dec 09:13 UTC)

Data: audit-data `slow1224/` (telemetry and 5-second books of polysim-slow). Findings: repo docs/slow-markets.md, "Two days on paper".

| script | what it answers |
| --- | --- |
| results.py TELEMETRY | result of every market, from settlements or from the next window's price to beat |
| split.py TELEMETRY | finished positions by price paid, side, kind, coin; before and since 23 Dec 5 AM NY |
| gaps.py, bycoin.py, combo.py | every live buy at its market's real end: by gap, coin, bot |
| sales.py | early sales against what the share paid at the end |
| vol.py, why.py, implied.py, calm.py | our price or the market's: who knew the end; size of the moves expected and real |
| volhist.py COIN | our forecast of the moves on two years of minutes (holidays: 10 to 15 % too high) |
| live53.py, lead15.py | the rule on every offer of the tape, by kind and side, sold or held |
| pastside.py, pasttab.py, pasthold.py, v34.py | the same split on the trades of 21 Nov to 20 Dec |
| realbot.py sets1.json | the real SlowBot code on the tape (gives v8w what it really made) |
| rnow.py ROWS | where every reward bot stands since a time (dashboard rows of paper-rewards) |
| v34look.py TELEMETRY SINCE BOTS | the first hours of v34 and v34b: every buy against the rule |
| coin.py COIN | does a coin come back after a move, or go on? two years of minutes: hardly |
| with.py, withtab.py | the month's buys by where the coin came from in the minutes before: no difference |
| hours.py DIR SHARES BACK PAYMIN | reward orders: what a market costs by the hour of the day (past week) |
| slowenv.py, v34.sh | the change on the server |

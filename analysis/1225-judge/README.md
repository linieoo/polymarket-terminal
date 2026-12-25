# The Friday check, 25 December 2026: reward bots and slow bots

Findings: repo docs/rewards.md, "Are the rewards worth what paper says?", and docs/slow-markets.md, "Four days on paper". Data: audit-data `judge1225/` (telemetry, middles, 5-second books of the slow bots, tape of the reward markets)
and the first tape `rewardtape15/`.

## Reward bots: what paper can't see

| script | what it answers |
| --- | --- |
| takers.py TAPE... | per market, side and minute: distance of the best offers, takers, later middle -> minutes.pkl |
| elastic.py | how many more takers come per cent that the best offer is better (an own level per market and side), and what they knew |
| attract.py OUT TAPE... -- $(cat args.txt) | the bots' own code on the tape, plus the takers who would have come only because of our price (reads minutes.pkl in the current folder; PYTHONPATH=<repo>/src) |
| grid.py, grid16.sh TAPE FOLDER OUT, grid300.sh | the same for any settings: net, with missing buyers, with doubled losses. This is where r19 and r20 come from |
| react.py TAPE | do the other makers react to a newcomer with a pair of orders? hardly |
| cut1225.py | cuts the server's records to size |

## Slow bots since Thursday

| script | what it answers |
| --- | --- |
| stand.py | where every slow bot stands, now and since Thursday 09:13 UTC |
| fri.py TELEMETRY | every buy since then at the real end of its market, by bot (needs results.json from ../1224-slowcheck/results.py) |
| kinds.py, both.py | every offer once, by kind, side, coin, day; since Thursday, and all four days together |
| early.py | what early sales cost against holding to the end |
| realbot25.py SETS.json | the real SlowBot code on a tape (TD = folder of the books, RES = folder of results.json, FROM = first second); lead.json, hold.json, hold2.json are the rules tried |
| deploy1225.sh | the change on the server (r19, r20, v9h, v35, v35b in; r10, r12 wound down; v11, v32, v33 out) |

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

## The morning of 25 December: flat graphs, v9h's loss, the reward bots' sideways hours

| script | what it answers |
| --- | --- |
| flat.py HOURS | on the server: which bots have gone quiet, by the hour, and the last points that the dashboard draws. **Run it after every deploy** |
| holds.py a1,a1fav,f4 [MB] | on the server: why fast bots don't trade (their written reasons), last fill, cash |
| cutnoon.py | cuts the server's records of that morning (audit-data `noon1225/`) |
| noon.py FOLDER, five.py, perbot.py | what the v bots lost that morning by end, side and bot; all five days together; every bot by side, with the cost of its early sales |
| lasted.py | offers that were gone within a second against those that stayed: no clear difference |
| cap3.json, exit4.json | a limit over all coins that end together (`all_end_usd`), and early sales only well above our price, on the three tapes, for realbot25.py |
| byhour.py, side.py | reward bots by the hour: rewards against trading, the dearest events |
| dates.py | markets whose question names an earlier day than the listing's end: 161 fills less than four days before that day lost 10.3c a share after half an hour, all others 2.7c |
| deploy1225b.sh | the change on the server (date rule, `all_end_usd` for v35 and v35b, v9h and v30 buy nothing more) |

Docs: repo docs/slow-markets.md, "The fifth day"; docs/rewards.md, "A sideways morning, and the day in the question".

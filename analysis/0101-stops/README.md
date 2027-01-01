# The stop of 1 January 2027, and all stops before it

Nobody could trade on Polymarket from 04:28:25.972 to 04:43:01.305 UTC (31 December, 11:28 to 11:43 PM in New York). What was found and
built is in the repo: `docs/stops.md`.

- `stops.py`, `allstops.py OUTDIR`: every minute without a trade since 14 December (from the recorder's log), and what the bots traded in it.
- `tradegaps.py OUT.json [HOURS]`: how long nobody trades while all is well (91 hours): why 15 seconds are enough.
- `replaystop.py`: a bot that wants to buy every 5 s, on the recording of the stop: without protection, with the exchange that refuses, with both.
- `seedstops.py data/exchange.json`: exact times of the stops of December, for the stripes on the dashboard. Run once, before the recorder's start.
- `instops.py`: what our bots traded in the exact times of December's stops.
- `redeploy.py`: stop, take the unreal trades back (`polysim.undo`), start; service after service.

Data: audit-data `live0101/` (minutes, trades inside the stops, status page).

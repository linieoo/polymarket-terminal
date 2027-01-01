# Look of Friday 1 January 2027

`friday.sh OUTDIR` runs on the server and collects everything in one go (copies of `flat.py`, `check1230.py`, `again.py`, `tweetresult.py`, `pauses.py`, `batch2.py` from the folders they come from, so one folder is enough); `cut0101.py` = `cut1230.py` from 30 December 12:00 UTC on.
Leave out everything between 04:28:25 and 04:43:01 UTC on 1 January and all `correction` / `void` rows: nobody could trade then (`../0101-stops`).

Here: the data is audit-data `live0101b/`. First a copy without the stop's trades (fills and marks 04:28:25 to 04:43:01 UTC of all but the reward bots, `correction` rows, `void` fills), then `load.py clean out`, `hbooks.py 1h`, `h.py` (hourly bots), `rest.py` (g12 and g8b, slow bots), `rew.py` (reward bots at the bid).

Results, 30 Dec 7:06 AM to 1 Jan 9:30 AM New York (then the hosting company was down until 1:41 PM), strict = without Bitcoin's move counted from the look 10 s after the buy:

| bot | hours | result | of the stake | strict |
|---|---|---|---|---|
| h3b | 40 | +$732 | +9.2 % | +3.2 % (t 0.9) |
| h10 | 39 | +$333 | +14.1 % | +3.0 % (t 1.0) |
| h11 | 34 | +$371 | +15.3 % | -2.7 % (t -0.5) |
| h9 | 25 | +$31 | +2.0 % | -10.7 % (t -1.0) |

Too few hours for a verdict. Musk's post markets: 0 of 48 cheap "Yes" of t4 came in, prices said 2.7; our forecast was worse than the market's in all three weeks that could be scored, Trump's better in both.

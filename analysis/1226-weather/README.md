# Weather markets, 26 December 2026

linie, 26 December: "cook real hard on weather bots … big analysis, patterns and stuff … build multiple strategies and look where it leads us".
What came out is in `docs/temps.md` on main (bots `k…`, service `polysim-kalshi`, and `w…`, service `polysim-temps`). Here are the scripts; the data are on branch audit-data, folder `weather1226/`.

## Collected on the server (Polymarket's and Open-Meteo's public interfaces, Iowa Mesonet, aviationweather.gov)

| script | what it reads |
|---|---|
| `wxcut.py` | the collector's files (`data/side`), cut down to temperature markets, reports and forecasts |
| `wxtrades.py` | every trade of every temperature market since 1 October (87 days) |
| `wxleaders.py` | the public leaderboard's weather wallets |
| `wxruns.py OUT FROM TO CALLS` | single runs of nine models (00 and 12 UTC, 1 October to 26 December) at 48 airports; stops at CALLS calls an hour |
| `wxprobe.py`, `wxlive.py` | how long after its start each model's run can be read |
| `wxwn3.py` | records Google's WeatherNext 3 (with its percentiles) from now on: old runs can't be fetched |
| `wxdepth.py` | one picture of all order books, for the size on offer |

## The study (`study/`, run from one folder with the unpacked data in `raw/`)

- `base.py` loads events, reports and prices; `mk.py`, `meta.pkl`, `books.py`, `panel.py` prepare them; `chk1.py`, `chk2.py`: do the reports give the official results (98.8 %)?
- **Who wins:** `wal*.py`, `wtypes.py` (winning wallets and their kinds), `minute.py`, `hourly.py`, `op93.py WALLET` (one wallet by hour and price), `stood.py` (how long the offer had been there),
  `winlag.py`, `speed.py`, `lat.py` (the race for the reports), `copywal.py`, `followlow.py` (copying), `whosmodel.py WALLETS` (whose forecast do they follow?).
- **What prices do by themselves:** `calib.py`, `morncal.py`, `lowreal.py`, `warmrule.py`, `smile.py`, `arb.py`, `opening.py`, `mktacc.py` (how far off the market's mean is), `underreact.py`, `newsreact.py` (how fast it follows a new run).
- **Our forecast:** `runs.py` → `curve.py` → `rest.py` → `day.py` → `dayeval.py day.pkl` (against the market, always learned from earlier days only) → `fresheval.py day.pkl` → `export.py OUT` (the numbers the bots use) →
  `replay.py` (the bots' real code on the recorded books) and `viewcheck.py` (does the bot see what the study sees?). `wn3all.py`: Google's model against the others at all airports. `makertest.py day.pkl`: resting orders at our own price.
- Older attempts, superseded: `intra*.py`, `emos*.py`, `daymix.py`, `evalmix.py`, `tape*.py`, `sim1.py`.

## Kalshi (the lead that held up)

Server: `wxkal*.py` read its public results and prices (events and candles by the hour and by the minute; data in audit-data `weather1226/kalshi`, `weather1226/kalmin`).

- `kmin.py` → `kalgrid.py KIND 0` builds one table every five minutes with both markets (always with the 0: the plain bell curve, as the bot has it; `ksp` = Kalshi's six spreads together).
- `kallead2.py`: who follows whom (the first version, `kallead.py`, is wrong: it took a range without a new quote for one without a price). `kallogit.py`, `kallogit2.py`: weights of price, level and fresh move by city and hour.
- `kaltape2.py KIND W OUT`: the level rule on every real trade of 62 days, minute by minute. `kalwhere.py`: by hour, city, price.
- `kalpnl.py KIND w a c half [without] [h0,h1] [new|old] [extra cost] [late steps] [max ksp]`: any rule on the recorded offers (new) or on the price history plus half the usual spread (old). a = weight of fresh moves, c = of the lasting gap.
- `replaykal.py OUTDIR [step s] [Kalshi late s] < kalshi.env` and `repk.py OUTDIR`: the bots' real code on 17 to 26 December, results by bot, day and side.
- `kalexit2.py` (selling), `kalmaker.py` (resting orders), `kalstart.py OUT.json` (the differences the bots start with), `mkenv.py` (the ten bots' settings), `mkw.py` (the four model bots').
- `leadpic.py`: both prices around a jump of Kalshi's, and where the results end; `taperun.py`: the 62 days in dollars by day (the two charts of linie's doc).
- `deploy1227.sh` (what was done on the server), `kalfirst.py [HOURS] [BUYS]` (how the k and w bots are doing, read only).
- `start/`: `kalshi.json` for `data/paper-kalshi/` and `errors.json` for `data/paper-temps/runs/` on the first start.

## Last winter's forecasts

`mosdata.py`, `mosfit2.py`, `moseval.py`, `stackday.py`: our forecast learned on last winter too (17 % more exact), `taketape.py`, `tapelow.py`: its bets on real trades (they lose). `ownlogit.py`: its weight next to the price, day by day (negative since the middle of December).

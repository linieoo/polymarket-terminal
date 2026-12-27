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
| `wxwn3.py` | recorded the free copy of Google's WeatherNext 3 from 26 December on; `polysim-weathernext` has replaced it |
| `wxtherm.py kalshi\|past\|probe` | thermometers that show the temperature before the official report: Kalshi's weather index (one-minute readings of the US airports), Japan, Finland, Singapore, Munich; `probe` measures how late every live source is |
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

## Google's hourly forecasts (27 December, the second lead)

What came out: `docs/temps.md` on main, "The second lead", bots w5 to w12. All 2,165 runs since 28 September are on audit-data, `weather1226/wn3` (`wn3-mean.npz`, `late.csv` = when each run was really in the storage; `wn3-spread.npz` = Google's own 10th and 90th percentile).

- `wn3pack.py` (server) packs the runs, `gruns.py` reads them, `gcurve.py` + `gday.py` (or `gview.py OUT` at any minute) turn them into a view of every event as the bots would have had it, `gbook.py`, `gtape.py` put prices and real trades beside it. `gall.sh` runs the whole first pass.
- `gscore.py`, `gpool.py`, `gstale.py`: what the forecast adds to the price, in log score. `g3.py`, `g3f.py`: the price made of three parts (newest run, market, runs of 3 to 8 hours before), weights always from other weeks. `glag.py`, `wn3avg.py`, `wn3older.py`: one run or a mean of several?
- `gspr.py`: does Google's own uncertainty (10th and 90th percentile of every run) make that price better? Until 13 December yes (+3.6 thousandths, t 4.9), since then no (+0.3, t −0.2), and never in dollars at the same limits. Not used by any bot.
- Money: `gcomp.py` (real trades, assumed offers before 17 December, recorded offers since), `gquote.py`, `greal.py`, `gloo.py`, `g3bets.py`, `gsum.py`, `gpnl.py FILE` (whole rules, dollars a day), `gstress.py` (other limits, wider spreads, later buys), `gplacebo.py`, `gwhere.py`, `gsince.py`.
- `gom.py` (the free copy is worthless), `gmaker.py` (resting orders lose), `gwho.py` (do the best wallets follow Google?), `greact.py` (how fast prices follow a run), `gfix.py` (corrections by airport), `gkal.py` (Kalshi and Google together in US cities).
- `gexport.py OUT`: the numbers of the bots ("google" in temps.json, `errors_wn3.json`, `habits.json`). `replayg.py FIRST LAST STEP ARGS NUMBERS OUT`: the bots' real code with the runs as they came in, `greplay.py OUT`: what it earned. `gcheck.py`: the bots see what the study saw. `w5.env`, `w5b.env`: the variants tried.
- `deploy1227b.sh` with `start/errors_wn3.json`, `start/habits.json`: what was done on the server.
- **Both leads together** (bots k11, k12): `kalgoo.py same|other`, `kalgoo2.py` (weights, the fresh rule, hours, weeks), `replaykg.py OUT kg.env` (the bots' real code; results with `repk.py OUT/paper-kalshi`), `deploy1227c.sh`. `gpic.py g3_a.pkl`: the rule's dollars by day, for the chart in linie's doc.

## Airport thermometers (27 December, not used by any bot)

What came out: `docs/temps.md` on main, "Airport thermometers". Readings on audit-data, `weather1227/therm` (`kalshi-minutes.csv.gz`, `past.csv.gz`, `probe.csv`), fetched on the server by `wxtherm.py` (`kalshi OUT [FIRST] [LAST]`, `past OUT`, `probe OUT MINUTES`; the probe takes FMI's empty minutes for readings).

- What an early report is worth: `NEWDAY=2026-11-12 DELAY=-600 gviewe.py wn3.npz OUT alone 5` (the views when every report is known 600 seconds before its time; 480 = as everybody has them), `gearly.py`, `gearly2.py` (recorded offers), `gtapeq.py` (the price of older days from the trades), `gearlyold.py`, `oldby.py` (older days, by airport).
- Real readings: `therm.py` (when each could be known), `nextrep.py` (how well the next report can be foretold; lines are as good as trees), `gviewt2.py OUT 60` (every likely report played through the view; `gviewt.py` = first version without Google's curve), `gearlyt.py`, `thlook.py` (recorded offers), `thold.py pt2 pt3` (older days next to the public view and to exact early reports).
- Others: `whoknows.py`, `whoknows2.py` (wallets that hit the next report), `react.py` (when prices learn of a report, by airport), `samehours.py`.
- A trap: the price series of older days stops at noon UTC, so US afternoons have none. `gtapeq.market` takes the last real trades instead; without that the first test on older days had lost nine of ten US markets.
- To repeat it on new days: fetch the recorded offers and `wxtherm.py kalshi`, then `gviewe.py` (480 and -600), `gviewt2.py`, `gearlyt.py`.

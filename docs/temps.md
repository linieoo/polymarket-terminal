# Temperature markets: the highest and lowest temperature of a day

`polysim-temps` (`src/polysim/temps.py`), bots `w…`, written on 26 December 2026 at linie's wish ("cook real hard on weather bots … build
multiple strategies and look where it leads us"). The other agent's weather services (`polysim-wx-*`, `src/polysim/weather/`) are separate and untouched.

## The markets

"Highest temperature in Paris on December 27?": 49 cities a day for the highest temperature, 25 to 45 for the lowest, always eleven ranges
(1 °C, in the United States 2 °F), opened about two days ahead. Since 23 October 2026 the airport's **routine weather reports** (METAR) on
aviationweather.gov settle them: every report whose time stamp falls on the local day, American ones to a tenth of a degree (the T group),
all others in whole degrees, rounded half up. Special reports (SPECI) don't count. Read that way the reports give the official winner in 98.7 % of the
highs and 98.9 % of the lows. Hong Kong goes by its observatory and is left out.

- Takers pay `0.01 × p × (1 − p)` a share, makers nothing. Smallest order 5 shares, prices in whole cents, no liquidity rewards.
- Highs: $0.7 to 1.2 million a day, spread 4c, $70 to $300 within 3c of the best offer. Lows: $55,000 to $95,000 a day, spread 24 to 40c, about $20.

## Who wins there

Every trade of 87 days (1 October to 26 December, `wxtrades.py`), by wallet. Takers as a whole earn +0.3 % after fees (+1.6 % in the lows), so **resting orders lose
on average**; tested with our own prices too: filled only when a real trade went through our price they lost 5 to 60 %, whoever trades with a resting order knows more.
About 50 wallets win week after week. They come in three kinds:

1. **After new forecasts.** `0a0c42f6b1` makes 26 to 30 % on what it buys 36 to 60 minutes after 1, 7, 13 and 19 UTC, when ECMWF's open data are out, and 4 to 15 % at other times.
   Its price moves 2.6c its way in five minutes and 3.7c in twelve hours, the result is 5.5c.
2. **Before the public feed.** Bots that buy one to three minutes after an airport's report is made; aviationweather.gov shows it after 3.5 minutes (United States), 5 (Europe,
   Asia), up to 15 (Mexico). All of them together make about $560 a day. A race we don't enter.
3. **One operator with three wallets** who starts a quarter past every hour and has been up almost every week: `93dd5294fb` buys only Yes on highs between 8 and 12 in
   the morning, local time (+24 %, a **moonshotter**: at 1 to 5c 14 % came in, at 5 to 10c 13 %, at 10 to 20c 22 %), `a3f0b63cc3` only No on highs in the same hours (+10 to 12 %), `6cd2a3a016` only
   lows, the day before (+17.5 %; No at 74c on average, Yes at 37c). About $15,000 in nine weeks on $130,000 of buys.

- **They most likely follow Google's WeatherNext 3** (published in September 2026). Put next to six weather models, its forecast is the one that explains on which side of the
  market they buy (t 2.4 to 3.2 for four of these wallets with the true temperature held fixed; the No buyer sides with it in 68 % of his buys and with the truth in 50 %). Google hands out hourly runs 7 h 10 min after their start,
  that is at ten past every hour. That fits an operator who starts at a quarter past.
- The offers they take had been standing: 58 to 72 % of them ten minutes earlier, 41 to 51 % an hour earlier. No speed is needed, a better price is.
- Copying them doesn't pay: the next offer after the lows' winner is 11c dearer.

## What prices do by themselves

- Highs: right on average at every hour and price, within 1 to 2c. Favourites (65 to 80c) come in 3 to 4c more often than they cost in the afternoon, long shots a little less often. After the spread nothing is left of it.
- Lows: the favourite is 7 to 13c too cheap measured at the middle, but the spread is 24 to 40c. On real offers all simple rules (favourite, long shot, warmer or colder side, fading a move) lose about the spread.
- Whole events were never offered under a dollar for more than seconds (0.01 % of the time).
- The market's own mean is off by 0.84 °C 36 hours before the day, 0.71 °C at noon before, 0.66 °C at midnight, 0.62 °C at 8 in the morning, 0.52 °C at 11. That is the number to beat.

## Our own forecast against the market

Nine weather models (ECMWF's IFS and AIFS, ICON, UKMO, GFS, ARPEGE, GEM, JMA and for American airports the NBM), read run by run from 5 November to 26 December
exactly as they could have been read at every hour, each corrected by how far off it usually is at that airport at that hour of the day, mixed with weights from earlier days,
plus the day's reports so far (`curve.py`, `day.py`; the scored days are 23 November to 26 December). Mean error in °C, ours and the market's own on the same markets:

| | 24 h before the day | 12 h before | midnight | 6 in the morning | 10 in the morning |
|---|---|---|---|---|---|
| highs: ours / market | 0.96 / 0.76 | 0.89 / 0.70 | 0.86 / 0.65 | 0.76 / 0.60 | 0.71 / 0.56 |
| lows: ours / market | 0.88 / 0.89 | 0.94 / 0.86 | 0.79 / 0.85 | | |

- **Highs: the market is 20 to 25 % more exact than nine public models together.** Next to its price our forecast has no weight at all. This is a market of professionals.
- **Lows: as exact as the market, but no money in it.** Mixing both chances foresees the results clearly better than either (log score 1.53 to 1.47 in the evening before), yet on the real offers of 18 to
  26 December what looks 3 to 10c too cheap loses 7 to 15c a share: spreads are 20 to 40c, and where an offer looks cheap to us its owner usually knows better.
- **Learning on which kinds of days the models are wrong** (clouds, wind, moisture, the day's range, the last runs' changes, airport by airport, `mosfit.py`) makes the forecast 6 % (highs) to 11 % (lows) more exact.
  Next to the market's price it is still worth nothing for the highs, and the lows still lose on real offers.
- **Fast trades on a new run:** prices start to follow about 5 hours after a run's start and need 3 to 7 hours. The move that is still to come when we can read the run is real, but 0.1 °C at most: nothing left after the spread.
- The airports' own forecasts (TAF, 18 airports name the day's highest and lowest temperature) are a quarter less exact than our mix and add 1 to 2 %.
- The shape of the book alone (bids and offers of the eleven ranges, no forecast) foresees nothing that can be bought.
- Lows bought in the first twelve hours of the market made 6.6c a share in one test and lost 2.7c when the bots' own code replayed the same days every half hour: luck.
- When a report rules a range out, two thirds of the money that is still bid for it is gone before aviationweather.gov shows the report, 60 to 180 seconds after its time stamp. All racers together make about $300 a day in that gap.

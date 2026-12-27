# Temperature markets: the highest and lowest temperature of a day

`polysim-temps` (`src/polysim/temps.py`, `src/polysim/kalshi.py`), written on 26 December 2026 at linie's wish ("cook real hard on weather bots … build
multiple strategies and look where it leads us"). Two services run it: `polysim-kalshi` with the bots `k…`, which follow Kalshi's prices, and `polysim-temps` with the bots `w…`,
which follow weather models. The other agent's weather services (`polysim-wx-*`, `src/polysim/weather/`) are separate and untouched.

**In short:** on Polymarket alone nothing simple earns money in the temperature markets, and public weather models are worse than its prices. One lead held up: for US cities the prices of Kalshi, a far larger
exchange, run 10 to 60 minutes ahead of Polymarket's. Ten bots follow them (since 27 December, on paper). Four more test Google's new weather model, which the best real wallets most likely use.

## The markets

"Highest temperature in Paris on December 27?": 49 cities a day for the highest temperature, 25 to 45 for the lowest, always eleven ranges
(1 °C, in the United States 2 °F), opened about two days ahead. Since 23 October 2026 the airport's **routine weather reports** (METAR) on
aviationweather.gov settle them: every report whose time stamp falls on the local day, American ones to a tenth of a degree (the T group),
all others in whole degrees, rounded half up. Special reports (SPECI) don't count. Read that way the reports give the official winner in 98.7 % of the
highs and 98.9 % of the lows. Hong Kong goes by its observatory and is left out.

- Takers pay `0.01 × p × (1 − p)` a share, makers nothing. Smallest order 5 shares, prices in whole cents, no liquidity rewards.
- Highs: $0.7 to 1.2 million a day, spread 4c, $70 to $300 within 3c of the best offer. Lows: $55,000 to $95,000 a day, spread 24 to 40c, about $20.

## The lead: Kalshi's prices run ahead

Kalshi asks for the same days in 11 US cities (highs) and 7 (lows), in six ranges of 2 °F. Its result is the day's climate report, which counts every minute, so its highs end 0.2 to 0.4 °C above the airport's hourly reports and its
lows below. That difference is known day by day for every city (`kalshi.json`, learned on). A bell curve fitted to Kalshi's six prices, moved by the difference and widened by its scatter, gives a chance for each of Polymarket's eleven ranges.
Kalshi's public prices need no account. New York, Chicago and Dallas are read from **another thermometer** there (Central Park, Midway, DFW) than here (LaGuardia, O'Hare, Love Field), the other eight cities from the same one.

- Minute by minute over 62 days (25 October to 26 December): what Kalshi moved in the last half hour, Polymarket makes up by 26 % in the next half hour, 28 % in an hour, 39 % in two (t about 4). Kalshi doesn't follow Polymarket.
- A gap that has been there for hours isn't closed soon, but Kalshi's side of it is right more often: next to Polymarket's price the gap has a weight of 0.3 (t 2.6) in the eight cities. In the other three only fresh moves count.

Two rules, both on the scale of the odds, each range priced by itself (making the eleven chances add up to 1 turns old offers into false bargains):

1. **level** (`lasting=1`): fair price half way between Polymarket's middle and Kalshi's chance;
2. **fresh** (`lasting=0`): the same, less the usual gap of the last hours (a running mean with a half-life of two hours; one to four are all alike).

Per share after fees, one bet a range and side, held to the end, 11 hours before the day until 1 in the afternoon. "Old" are 25 October to 16 December, on **real trades** for the level rule and on the price history with
half the usual spread added for the fresh one; "new" are the real offers recorded from 17 to 26 December:

| | old, Yes | old, No | new, Yes | new, No |
|---|---|---|---|---|
| level, from 4c | +4.0c (518 bets with the new days, t 2.5, +27 % of the money) | +2.1c (843, t 1.9, +3 %) | +9.8c (100, t 2.3) | +6.2c (122, t 2.0) |
| level, from 7c | +4.9c (251, +37 %) | +3.6c (487, t 2.3, +9 %) | +12.8c (43) | +8.5c (75) |
| fresh, from 4c | +3.1c | +3.2c | +8.3c (t 2.2) | +5.4c |
| fresh, bolder, from 7c | +4.9c (115) | +6.3c (144, t 1.8) | +8.5c (66, t 2.2) | +6.4c (76) |

- **Not proven.** The values of t are around 2 to 3, the first two weeks (25 October to 9 November) lost 3.5c a share, and the last nine days were kinder than the seven weeks before.
- By price: Yes for 12 to 20c earned most (+66 %), under 6c nothing. By hour: 17 to 11 hours before the day nothing (Kalshi's own book is still wide), 5 to 9 in the morning a loss with both rules, before and after that good.
  When Kalshi's six spreads add up to more than 20c the bets on highs earn nothing (`wide`; the lows' books are wider and stand 50c).
- **Speed:** bought five minutes later, half of the gain is gone on the new days. The bots look every 20 seconds.
- Holding to the end beats selling after 15 minutes to 4 hours. Selling as soon as somebody pays the fair price keeps about 60 % of the profit with much smaller swings.
- New York, Chicago, Dallas: the level rule loses, the fresh one made +8.6c (Yes) and +2.8c (No) on the old days and nothing on the new ones. Dallas lost on both sides.
- Lows without New York: only Yes, +7.8c a share (106 bets, t 1.9), up in all four periods; No is zero or worse. Few bets, thin books.
- Resting orders priced after Kalshi: zero before the day, a loss during it.
- The picture behind it (`leadpic.py`, 494 jumps of Kalshi's chance by 10c or more within half an hour): measured from Polymarket's price half an hour before, Kalshi goes from −6c to +9c and stays there; Polymarket is at +2c at that moment,
  +4c after half an hour, +6c after an hour, and doesn't get further in three hours. The results end at +7.5c.
- **From 14 March 2027** (daylight time) Kalshi's climate day runs from 1 in the morning to 1 in the morning, Polymarket's from midnight to midnight: look at the lows again then.

### The bots `k1` to `k10` (`deploy/vps/kalshi.env.example`)

What the bots' own code did with the recorded offers of 17 to 26 December (sizes assumed: 150 shares at the best offer, 40 in the lows):

| bot | rule | bets | came in | a win / a loss | result |
|---|---|---|---|---|---|
| k1 | level, from 4c, $20 | 175 | 49 % | $34 / $19 | +$1,228 (+37 %) |
| k2 | fresh, from 4c, $20 | 182 | 55 % | $25 / $18 | +$1,028 (+30 %) |
| k3 | fresh, bolder, from 7c, $50 | 170 | 54 % | $50 / $38 | +$1,633 (+23 %) |
| k4 | level, Yes up to 20c, $10 (moonshots) | 61 | 20 % | $86 / $9 | +$591 (+108 %) |
| k5 | level, lows, Yes until 5 in the morning, Kalshi's spreads up to 50c together | 14 | 64 % | $26 / $11 | +$180 on $162 |
| k6 | k1 that sells at 3c over the fair price (the calm one) | 179 | 54 % | $22 / $14 | +$897 (+26 %) |
| k7 | level, from 7c, $50 | 88 | 50 % | $66 / $41 | +$1,094 (+29 %) |
| k8 | fresh, New York, Chicago, Dallas | 79 | 54 % | $15 / $17 | +$18 (+1 %) |
| k9 | level, 9 in the morning to 5 in the afternoon, from 5c | 158 | 56 % | $24 / $19 | +$821 (+27 %) |
| k10 | mostly fresh, a little level, from 4c | 211 | 51 % | $26 / $19 | +$854 (+21 %) |

They are ten looks at one idea, not ten ideas: a good or bad week will show in most of them at once. **How to judge them:** after two weeks (about 10 January) the level and the fresh rule have some 300 bets each. Expect a third of the result of the
nine days, +2 to +4c a share. Under zero after 300 bets, or a bid five minutes after the buy that is below the price paid on average, means the lead is gone (`why.edge` and the views in `data/paper-kalshi` tell).

### The bots `w1` to `w4` (`deploy/vps/temps.env.example`)

An open test of Google's WeatherNext 3 (next section): old runs of it can't be had for free, so nothing could be tested beforehand, and without it our forecast loses. w1 bets on tomorrow's lows, w2 on Yes and w3 on No for highs between 8 and noon at the place (the three
things the best operator does), w4 buys tomorrow's highs in the two hours after a new run. The runs we can read for free come four times a day, 9.7 hours after their start; Google itself hands out hourly runs after 7.2 hours. That needs an approved Google account (WeatherNext Data Request Form).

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
- **Learning on which kinds of days the models are wrong** (clouds, wind, moisture, the day's range, the last runs' changes, airport by airport), with last winter's forecasts too, makes the forecast 17 % more exact.
  Next to the market's price it is still worth nothing: on real offers its bets lose 8 to 14c a share. Since the middle of December its weight next to the price is even negative (highs in the US −0.24, t −2.4): prices stay away from the public models, and are right to.
- **Fast trades on a new run:** prices start to follow about 5 hours after a run's start and need 3 to 7 hours. The move that is still to come when we can read the run is real, but 0.1 °C at most: nothing left after the spread.
- The airports' own forecasts (TAF, 18 airports name the day's highest and lowest temperature) are a quarter less exact than our mix and add 1 to 2 %.
- The shape of the book alone (bids and offers of the eleven ranges, no forecast) foresees nothing that can be bought.
- Lows bought in the first twelve hours of the market made 6.6c a share in one test and lost 2.7c when the bots' own code replayed the same days every half hour: luck.
- When a report rules a range out, two thirds of the money that is still bid for it is gone before aviationweather.gov shows the report, 60 to 180 seconds after its time stamp. All racers together make about $300 a day in that gap.

# Temperature markets: the highest and lowest temperature of a day

`polysim-temps` (`src/polysim/temps.py`, `src/polysim/kalshi.py`), written on 26 December 2026 at linie's wish ("cook real hard on weather bots … build
multiple strategies and look where it leads us"). Two services run it: `polysim-kalshi` with the bots `k…`, which follow Kalshi's prices, and `polysim-temps` with the bots `w…`,
which follow weather models. The other agent's weather services (`polysim-wx-*`, `src/polysim/weather/`) are separate and untouched.

**In short:** on Polymarket alone nothing simple earns money in the temperature markets, and public weather models are worse than its prices. Two leads held up. For US cities the prices of Kalshi, a far larger
exchange, run 10 to 60 minutes ahead of Polymarket's: ten bots follow them (since 27 December, on paper), two more use both leads. And the newest hourly run of Google's WeatherNext 3, read straight from Google's storage, knows a little that the prices don't:
eight bots trade on that for all cities (since 27 December, on paper).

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

## The second lead: Google's newest forecast

Google starts its weather model WeatherNext 3 every hour and puts the result into its own storage some six and a half hours later (measured since 14 December: 6.2 to 6.7 hours, the main runs of 0, 6, 12 and 18 UTC 6.7 to 7.4 hours). Only accounts
that Google has let in can read it; linie applied on 27 December and got in the same day. `polysim-weathernext` (`src/polysim/weathernext.py`, service of the same name, a Python environment of its own) writes every run at our airports into the
bots' folder. All 2,165 runs since 28 September were fetched for the tests (audit-data `weather1226/wn3`, scripts `g*.py` in analysis-data `analysis/1226-weather/study`). Every number below uses a run only from the minute it was in the storage.

- **The best forecast we have.** Mean error of the highs on the same days as in the table further down, Google alone / nine models / the market's price: 24 hours before the day 0.84 / 0.97 / 0.76 °C, midnight 0.75 / 0.87 / 0.65, 6 in the morning
  0.68 / 0.79 / 0.60. Mixing the nine models in adds nothing. Still, the market alone is more exact than Google alone.
- **But it is the first forecast that adds something to the price.** Both chances together foresee the results better than the price by 31 (36 to 24 hours before the day, t 7.9), 12 (24 to 12 hours, t 3.6), 6, 1, 3, 7 (4 to 7 in the morning, t 2.8), 6, 7
  and 13 (11 to 13 hours, t 4.9) thousandths of the log score, and by as much since 14 December. The nine models: 0.
- **Only the news counts.** Next to a weight of 1.0 for the market's price the newest run gets 0.34 and the mean of the runs three to eight hours older −0.17: what they said is in the price by now. A mean of the last four runs is the more exact forecast
  (by 1 to 2 %) and the worse one to trade on. That is also why **the free copy on Open-Meteo is worthless** (four runs a day, 9.7 hours after their start): it adds nothing between 12 hours before the day and 7 in the morning, and the rule below loses with it.
- Prices follow a new run slowly: a tenth of its change within two hours. No race.
- **Google's own uncertainty is in the prices now.** Its 10th and 90th percentile tell well how far off it will be, and with them the price above gained another 3.6 thousandths until 13 December (24 hours before the day to 1 in the afternoon, t 4.9; +7.2 the day before, t 5.8).
  Since 14 December, when the runs began to come in time, that is gone (+0.3, t −0.2), while what the news itself adds has stayed the same (+7.2 before, +7.4 since). In money: more bets, no better ones (No from 6c +4.2 % instead of +5.7 %, recorded offers +5.9 % instead of +8.9 %). Not built in; the percentiles are kept for later tests.

**The rule** (`google=1`): buy when the offer is 6c or more under the price made of those three parts; **No from 24 hours before the day until 1 in the afternoon, Yes only from midnight on** and for 50c at most; hold to the end. Per day, at $20 a bet:

| | 25 October to 16 December: price history plus half the usual spread | 17 to 26 December: recorded offers |
|---|---|---|
| No | 20 bets, +5.7 % of the money, +$22 (t 3.1) | 21 bets, +8.9 %, +$38 |
| Yes | 8 bets, +14.8 %, +$24 (t 1.7) | 11 bets, +12.4 %, +$28 |
| both | 26 bets, +10.6 %, **+$56 (t 4.2, up on 39 of 53 days, deepest fall $201)** | 31 bets, +13.4 %, +$82 (t 1.5, 5 of 9 days) |
| both, from 5c / from 8c | +7.9 % / +11.1 % | +2.0 % / +22 % |
| both, with the free copy instead | +6.7 % on a quarter of the bets | −17.5 % |

- **It holds up:** seven of nine weeks up with No and with Yes, all parts of the world up but northern Europe (zero); the same with fixed weights (+12 %, t 4.2), when the spread is 2c or 4c wider than usual (+7.4 %, +5.8 %), and when it buys an hour later (+7.3 %). On real trades
  (the first one that was cheap enough) No earns +2.8c a share from 5c on (5,173 bets, t 5.3), since 17 December +2.3c (969 bets, t 2.6).
- **What speaks against it:** until 14 December nobody could have done this, because the hourly runs of the weeks before were put into the storage later. Only the last two weeks show what is left when others read them at the same moment, and nine recorded days
  prove nothing by themselves (3 to 4c edges even lost there).
- Yes on the day before earns nothing. Below 5c the spread eats it all. Selling as soon as somebody pays 2c more than the fair price halves what No earns, but not what Yes earns, with much smaller swings (`w11`).
- **Lows** have spreads of 20 to 40c. Two corners are up in all four tests (both kinds of offers, old and new real trades): No from 36 to 24 hours before the day (+4 to +8c a share, three to six bets a day) and Yes between 8 and 13 h (+1 to +7c). From the day before until midnight Yes loses 10c on recorded offers (t −2.4).
- Resting orders lose even when this forecast prices them: up to 50 % in the lows, up to 25 % in the highs. Only before the day and 7 to 10c under the price they come out around zero. Whoever trades with them knows more.

### The bots `w1` to `w12` (`deploy/vps/temps.env.example`)

What the bots' own code did with the recorded offers of 17 to 26 December and Google's runs as they came in (150 shares at the best offer, 40 in the lows; numbers fitted on the days before):

| bot | rule | bets | came in | a win / a loss | result |
|---|---|---|---|---|---|
| w5 | highs, No, from 24 hours before until 13 h, from 6c, $20 | 128 | 73 % | $10 / $20 | +$238 (+10 %) |
| w6 | highs, Yes, midnight to 13 h, from 6c, up to 50c, $20 | 147 | 36 % | $44 / $20 | +$368 (+13 %) |
| w7 | w5 from 8c on, $50 | 37 | 81 % | $23 / $46 | +$328 (+21 %) |
| w8 | moonshots: highs, Yes up to 35c that costs a quarter less than it is worth, $10 | 117 | 24 % | $38 / $10 | +$178 (+17 %) |
| w9 | lows, No, 36 to 24 hours before the day, from 5c | 47 | 88 % | $5 / $20 | +$65 (+8 %) |
| w10 | lows, Yes, 8 to 13 h, from 5c | 78 | 64 % | $11 / $13 | +$146 (+12 %) |
| w11 | w6, sold as soon as somebody pays 2c more than the fair price | 150 | 68 % | $32 / $14 | +$425 (+15 %) |
| w12 | w5 from 5c on, but only in the half hour after a new run has come in | 200 | 75 % | $10 / $20 | +$396 (+12 %) |

w11 and w12 are the best of eight variants tried on these same days, so their numbers flatter most. The other six were up too: w5 sold early +5 %, w6 only after new runs +9 %, up to three buys a range +13 % (No) and +14 % (Yes), from 4c on +5 % and +9 %.

w1 to w4 are older: rules written before we had Google's old runs, with a mix of all models. With the hourly runs the same offers brought w1 −13 % (−$310), w2 −2 % (−$16), w3 −2 % (−$63) and w4 −11 % (−$358). So they stopped buying on 27 December
(`from_h=99`), and since their last bets were decided they are out (30 December).

w5 to w12 need the hourly runs. If the newest one is more than ten hours old (usual: 6 to 8.5), they wait: Open-Meteo's copy is no replacement.

The first five of these days brought next to nothing (w5 −$3, w6 +$61, w8 −$97), the last five nearly all of it.

**How to judge them:** look on 10 January. Expect a third to a half of the nine days' result: +3 to +6 % of the money for w5 and w6 together, some 80 bets a day for all eight. Under zero after 300 bets of w5 and w6 means that the others have closed the gap.

### Both leads in one price (`k11`, `k12`)

In the eight US cities with one thermometer for both exchanges each lead adds something to the other (log score next to Polymarket's price, thousandths: Kalshi +15 and Google's news +7 before the day, together +21; +6, +18 and +23 between midnight and 8 in
the morning). `kalgoo.py`: the fair price on the scale of the odds = halfway from Polymarket's middle to Kalshi's, plus 0.35 times the logarithm of (chance after Google's newest run / chance after its runs of three to eight hours before). From 4c on, $20 a bet:

| | 25 October to 16 December (half the usual spread assumed) | 17 to 26 December (recorded offers) |
|---|---|---|
| Kalshi alone (k1) | 863 bets, +7 %, +$1,204 (t 1.3) | 179 bets, +42 %, +$1,508 |
| Google's news alone | 502 bets, +6 %, +$643 (t 1.0) | 85 bets, −7 %, −$126 |
| both (k11) | 1,369 bets, +11 %, +$2,958 (t 1.8) | 247 bets, +35 %, +$1,734 |
| Kalshi's fresh moves alone (k2) | 313 bets, +5 %, +$329 (t 0.9) | 130 bets, +57 %, +$1,470 |
| fresh moves and Google's news (k12) | 919 bets, +15 %, +$2,683 (t 2.2) | 202 bets, +41 %, +$1,640 |

Both together beat Kalshi alone in eight of ten weeks. Google's weight may lie anywhere between 0.2 and 0.5. In New York, Chicago and Dallas nothing helps. The bots' own code on the recorded days: k11 +$1,282 where k1 made +$1,133 on the same days, k12 +$896 where
k2 made +$735. `polysim-temps` writes the news of the US events to `data/paper-temps/google-news.json` every minute, `polysim-kalshi` reads it there; while it is older than five minutes, k11 and k12 don't buy.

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

- **What they know is not simply Google's newest forecast**, as we thought before we had its old runs. `93dd5294fb` earns +21 % on what Google calls cheap too and +28 % on the rest (since 14 December +4 and +32 %), `6cd2a3a016` +14 and +23 %;
  only the No buyer does better with Google on his side (+9 and +5 %). They buy 30 to 60 minutes after a run is in the storage, so they may well read it, next to something better.
- The offers they take had been standing: 58 to 72 % of them ten minutes earlier, 41 to 51 % an hour earlier. No speed is needed, a better price is.
- Copying them doesn't pay: the next offer after the lows' winner is 11c dearer.

## What prices do by themselves

- Highs: right on average at every hour and price, within 1 to 2c. Favourites (65 to 80c) come in 3 to 4c more often than they cost in the afternoon, long shots a little less often. After the spread nothing is left of it.
- Lows: the favourite is 7 to 13c too cheap measured at the middle, but the spread is 24 to 40c. On real offers all simple rules (favourite, long shot, warmer or colder side, fading a move) lose about the spread.
- Whole events were never offered under a dollar for more than seconds (0.01 % of the time).
- The market's own mean is off by 0.84 °C 36 hours before the day, 0.71 °C at noon before, 0.66 °C at midnight, 0.62 °C at 8 in the morning, 0.52 °C at 11. That is the number to beat.

## Airport thermometers: a report known before it is made (27 December, not used)

Between two official reports the airports' own thermometers go on. Who reads them knows the next report better than the price does.

- **What it would be worth.** With the next report known exactly ten minutes before its time, the highs' rule (8c under our price, $20 a bet, 8 AM to 8 PM local, 48 airports) makes +$782 a day on the recorded offers of 18 to 26 December (+44 %, up on all nine days),
  and against the real trades of 12 November to 16 December $810 a day (34 of 35 days up). With the reports everybody has it loses $59 a day on the same recorded offers, and a report known one minute after its time is worth nothing any more. Lows: a fifth of it.
- **Who has readings in time, free and without an account:** Kalshi's own weather index for New York, Chicago, Miami, Houston and Dallas (`/live_data/weather/{city}`, every minute, 2 to 3 minutes late, whole °C, also for past days), Helsinki (FMI, every ten minutes, under 8 late),
  Tokyo (JMA, 7 late), Singapore (data.gov.sg, 3 late). Too late: Germany (32 minutes), Poland (40), Israel (22), the US weather service (20). Only with a login or paid: South Korea, France, Spain, the Netherlands, New Zealand. None found: Taipei, Cape Town, Kuala Lumpur, Guangzhou, Istanbul, Ankara,
  Lucknow, and just there the early report is worth most ($25 to $50 a day each).
- **A reading is not the report.** Eight minutes before a US report the last one is off by 1.00 °C, Google's curve on top of it by 0.69 °C (right to the °F in 38 %), with the thermometer 0.44 °C (54 %). Reports elsewhere come every half hour in whole degrees: 0.46 °C, with the thermometer 0.39 °C.
- **What the real readings earn** at the five US airports, a day at $20 a bet: 35 older days (real trades) from 8c +$12 instead of +$4 without them (an exact early report: +$36), from 12c +$26 instead of +$5 (+$49); 17 to 26 December +$24 instead of +$32, and +$45 instead of +$29. The view gets better by
  1.7 thousandths (t 0.8) and 5 (t 0.9). In nine days alone all eight airports made $68 a day, which the older days didn't confirm. Too little and too uncertain for a bot.
- **How fast others are.** The last buy at 5c or more in a range that a report rules out comes 66 seconds after the report's time in Warsaw, Munich, Istanbul and Ankara, 4.1 minutes after it in Madrid, 84 seconds *before* it in Wellington, 2 to 5 minutes before it in São Paulo, Panama, Amsterdam and Jeddah: the report is out then,
  and within seconds nothing is left. 71 wallets that hit the next report again and again (45 % of their buys instead of 7 %) made $206 a day together.

The readings of past days can be fetched at any time (`wxtherm.py` on analysis-data), so this test can be repeated on new recorded days without a bot.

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

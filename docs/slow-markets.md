# Slow Bitcoin and Ether markets

Research of 21/22 December 2026 on all trades since 1 November (about 900,000 in the BTC and ETH markets
"above $K at noon", "between $K1 and $K2" and "will it hit $K"). Scripts: branch `analysis-data`,
`analysis/1221-night/slow`. The bots are `polysim-slow` (`src/polysim/slow.py`, fair prices `slowfair.py`).

## The markets

| Kind | How it settles | Open for | Taker fee | Liquidity rewards |
|---|---|---|---|---|
| above, between | Binance 1-minute close at 12:00 New York (550 of 550 checked) | 7 days, 11 strikes / buckets a day per coin | 0.01·p·(1−p), at most 0.25c a share (**since 21 November; 0.07·p·(1−p) before**, see "The fee before 21 November") | none |
| hit | Binance 1-minute high or low touches the strike | week, month, year | same | $1-5 a day on a few |
| hourly, 4-hour, daily Up/Down | Chainlink 60 s average, start against end, like 5m | the window | same | none |

## The fair price

`slowfair.py`: a volatility forecast from the last hour, 6 hours, day, week and month, times the rhythm of the
week in New York time, and the measured frequency of moves of that many standard deviations. No trend is assumed.
It is as good as the market's price on average, not better; it only finds the trades where the market strays.
In the last three hours `minutes.LeadFair` takes over: the same idea with the moves of the last 5 and 15 minutes in
it. There it is a little better than the price takers pay (log loss 0.1437 against 0.1483).

Windows that settle on the average of their last minute count as ending 40 seconds earlier. Until 22 December 2026, 11:30 UTC, no forecast
looked less than a minute ahead, so in the last 100 seconds of such windows the price was too unsure: over 83 5- and 15-minute windows of that
night its log loss was 0.386, and 0.357 with the mistake repaired (the middle of the book: 0.336; `lastfix.py`, `lastfix3.py`). Bots sold
winners too cheaply then and kept losers for a price nobody would pay. Older tests of short windows here still have it.

## What pays and what does not

* Buyers of long shots (5-40c) lose 2-5c a share; favourites at 60-95c are 2-4c too cheap, most of all days before
  the end. Known elsewhere as "the market overprices volatility".
* The bots of `polysim-slow` replayed on real trades ($1,000 each, $20 a buy, one buy per market, exposure cap $2 per
  1 % move), 1 Nov - 20 Dec, 49 days:

| Rule | Buys | Result | Per buy | Per buy without Bitcoin's direction | Deepest fall |
|---|---|---|---|---|---|
| v1: 1-7 days left, edge ≥ 2c, 60-95c | 590 | +$297 | +2.5 % | +2.7 % | $132 |
| v3-like: 2-7 days left, edge ≥ 4c | 343 | +$75 | +1.1 % | +3.5 % | $252 |
| 1-3 days left, edge ≥ 3c, cap $5 | 491 | −$274 | −2.8 % | +3.1 % | $404 |
| **v4: 15 min - 2 h left, edge ≥ 2c, 60-98c, cap $10** | 232 | +$392 | +8.4 % | +5.6 % (t 3.4) | $56 |
| no exposure cap | 450 | −$440 | −4.9 % | +4 % | $736 |

  So the edge is about 2-3 % a buy, $3-6 a day on $1,000, and one week's luck is several times larger. The column
  "without Bitcoin's direction" subtracts a perfect hedge; counted by weeks it is only 1-2 standard errors from zero.
* The last two hours before noon are the best part (v4): all four kinds (BTC and Ether, above and between) and both
  halves gained, and a taker 30, 60 or 120 seconds later still got the same result. Between 3 and 24 hours before the
  end there is nothing. Takers spent $7,500 a day at such prices, a median of $360 per market, so v4b tries $200 a buy.
  It is one moment a day: 48 days, five buys on a normal day, one loss in ten. The gain is the same with a Bitcoin price
  that is 2 minutes old (+6 %, t 3.8). The daily Up/Down windows (noon to noon) show the same pattern (25 buys, +4 %, t 2.4),
  so v4 trades them too.
* Out of sample, 1 Sep - 31 Oct, direction taken out: BTC 141 buys +4.5 % (t 2.3), Ether 110 buys +5.3 % (t 2.8), both
  months up for both.
* **Either side, sold at fair (v5).** 15 to 175 minutes before noon, asks of 0.30-0.95 that are 4c or more under fair, up to
  five buys per market 10 minutes apart, sold at the next price somebody got 2 s or more after the market pays our fair
  price. $50 a buy, BTC and Ether together, 1 Sep - 20 Dec (109 days, four sets of 34-61 days, each of them up):

  | | Buys | Direction-free | t | Raw a day / standard deviation |
  |---|---|---|---|---|
  | v5 | 1,083 | +5.9 % | 7.6 | +$47 / $101 |
  | one buy per market, sold at fair | 348 | +5.9 % | 7.0 | +$18 / $43 |
  | one buy per market, held | 348 | +7.5 % | 4.7 | +$39 / $99 |
  | favourites only, 2c, held (v4) | 526 | +5.7 % | 5.1 | +$22 / $84 |

  By month: +6.4 %, +7.0 %, +4.8 %, +6.0 %. With a Bitcoin price 5 s old and the sale 15 s after the signal still +5.1 %
  (t 4.4). Two thirds of the buys are sold early, after 47 minutes on average; the rest is held to the end.
* Solana, 12 Nov - 20 Dec: v4's rule 32 buys +7.2 % (t 3.8), v5's 48 buys +11 % (t 9.7), so v4 and v5 trade Solana and
  XRP too. Small markets: about $3,000 of trades in a day's last three hours (Bitcoin $180,000, Ether $35,000).
* The bigger the gap, the better: +3.7 % a buy at 3 to 4c, +4.9 % at 4 to 5c, +6.5 % at 5 to 7c, +8.8 % at 7 to 10c, +15 % at 10
  to 15c and +28 % above (1,531 buys, price 2 to 3 s old). A stake that grows with the gap (v5s: $20 at 4c up to $60 at 12c)
  earned 6.2 % instead of 5.1 % on the same money, with the same swings.
* Takers spent about $5,500 a day at v5's prices (Bitcoin $4,300, Ether $1,200, Solana $70).
* Further from the end the pattern fades: 3 to 4 hours +3.6 % (t 2.1), 4 to 6 hours +1.6 %, 9 to 13 hours nothing; days ahead
  +1 % to +2 % when sold at fair.
* The limit on dollars per 1 % move costs trades: near the end one $20 buy moves $5 to $20 per 1 %. At 10 a third of v4's
  buys fell away, so v4 and v4c got 40, v5 60.
* Selling at our fair price (v4c) halves the gain (+3 % to +4.5 % a buy instead of +7 %) and cuts the swings of a day to a
  third. Up to five buys 10 minutes apart pay the same per buy as one.
* The hedge itself is about 14 % too big (regressing results on the hedge gives a slope of 0.86, not 1), which matters for
  sets of trades that all lean one way: Bitcoin fell from $70,000 to $45,000 in these weeks. Results are now read as "what is
  left when Bitcoin's direction paid nothing" (the intercept), v4: +6.7 % (t 3.7).
* Skill repeats here: of 209 wallets with 8+ days in both halves, November's best 25 (t > 1.7) made +1.5 % in December on
  $2.3M, the worst 62 lost 1.8 %. "A good wallet bought it in the last 24 hours" adds about 1-3c a share to our own edge
  within the same expiry and side, but a replay with $1,000 and the direction limit gained little (+2.7 % instead of +2.3 % a
  buy), so no bot follows them. A second fair price from the neighbouring strikes did not help either.
* A real hedge does not rescue it. Polymarket's own BTC and ETH perpetuals cost 0.04 % per trade, and near the end
  the hedge has to turn over $100 for every $1 bought: hedging tightly loses everything to fees, a wide band
  (rebalance at $8 per 1 %) keeps +3.7 % a buy, but with worst days as bad as without a hedge.
* "hit" markets: the market knows better than this model. No bot.
* Resting orders around the fair price lose 0.5-0.7c a share; combinations of strikes that cannot lose: cents.

## Strikes at every full hour

"Bitcoin above 45,800 on December 21, 10PM ET?": 24 events a day with about 20 strikes for Bitcoin and 16 for Ether, open for
the two hours before, settled on the close of Binance's hourly candle, fee 0.01. About $43,000 a day is traded on Bitcoin's and
$17,000 on Ether's. The same fair price finds bargains here more often than anywhere else. The table is from the first ten days
we had (12 to 21 December: prices real takers paid, up to five buys a strike 5 minutes apart, sold as soon as somebody sold at
our fair price or more, the sale booked at the next print, Bitcoin price 1 to 5 s old, Bitcoin's direction taken out):

| gap to the fair price | buys | a buy earns |
| --- | --- | --- |
| 0 to 1c | 107 | -2.3 % (t -1.3) |
| 1 to 2c | 112 | +1.3 % (t 1.0) |
| 2 to 3c | 113 | +2.1 % (t 1.9) |
| 3 to 4c | 99 | +4.8 % (t 3.7) |
| 4c and more | 205 | +10.3 % (t 4.9) |

The 24 days before, which the rule was not made from, say the same: over all 34 days (18 November to 21 December) 1,012 buys at 4c
and more earned +8.5 % each (t 8.0), +8.4 % with prices 5 seconds old. Ether, 34 days: 507 buys, +6.0 % (t 3.6). Only the amounts are
small: takers spent $1,650 a day at gaps of 4c and more, a typical trade is $15. Bot v8 ($20 to $60, all offers at 3c and more), v8w
also buys long shots from 5c.

## The rule in every slower market

Either side at 30 to 90c, 4c or more under the fair price, up to five buys 5 minutes apart, sold at the fair price, Bitcoin (coin)
price 3 s old, direction taken out:

| market | days | buys | a buy earns |
| --- | --- | --- | --- |
| Bitcoin strikes at every full hour (to 95c) | 18 Nov - 21 Dec | 922 | +9.0 % (t 8.0) |
| Ether strikes at every full hour (to 95c) | 18 Nov - 21 Dec | 507 | +6.0 % (t 3.6) |
| Bitcoin 4-hour windows | 1 Sep - 17 Nov | 1,648 | +5.6 % (t 11.6) |
| | 18 Nov - 21 Dec | 377 | +3.0 % (t 2.8) |
| Ether 4-hour windows | 18 Nov - 21 Dec | 197 | +3.2 % (t 1.3) |
| Solana 4-hour windows | 18 Nov - 21 Dec | 83 | +4.2 % (t 1.6) |
| XRP 4-hour windows | 18 Nov - 21 Dec | 92 | +7.0 % (t 2.6) |
| Bitcoin hourly windows | 1 Sep - 17 Nov | 4,924 | +5.4 % (t 17.5) |
| | 18 Nov - 20 Dec | 1,351 | +2.1 % (t 3.9) |
| Ether hourly windows | 17 Sep - 17 Nov | 1,840 | +6.8 % (t 12.2) |
| | 18 Nov - 20 Dec | 624 | +4.9 % (t 4.5) |
| Solana hourly windows | 1 Oct - 17 Nov | 475 | +6.5 % (t 3.5) |
| | 18 Nov - 21 Dec | 207 | +4.9 % (t 2.2) |
| XRP hourly windows | 7 Oct - 17 Nov | 160 | +6.7 % (t 2.9) |
| Bitcoin daily window, last 3 hours | 1 Sep - 17 Nov | 118 | +8.2 % (t 7.0) |
| Ether daily window, last 3 hours | 1 Sep - 17 Nov | 96 | +5.8 % (t 1.9) |

5-minute windows of XRP, Dogecoin, BNB, HYPE, Ether and Solana: nothing (XRP looked good for nine days and lost it all in the next
three).

## All rules together

The same rule in all of these markets on the trades of 17 September to 20 December (95 days), one after the other with one book of positions and with real
sizes in and out (`seqall.py`): a buy is no bigger than what the real taker got, a sale no bigger than what the real taker sold. Fees paid, the coins'
direction not taken out:

| stake | most on a side | first at every offer (our price 3 s old): a day | swing (sd) | days up | worst day | always two seconds late: a day | days up | worst day |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| $20 | $100 | +$127 | $117 | 89 % | -$121 | +$87 | 80 % | -$199 |
| $20 | $20 | +$109 | $84 | 96 % | -$45 | +$65 | 85 % | -$70 |
| $50 | $50 | +$161 | $149 | 91 % | -$117 | +$105 | 81 % | -$162 |
| $100 | $100 | +$199 | $202 | 91 % | -$242 | +$141 | 78 % | -$241 |
| $250 | $250 | +$242 | $260 | 91 % | -$445 | +$193 | 77 % | -$215 |

"Two seconds late": we only get to buy or sell on the next trade of the kind, two seconds later or more, and only when it is still good. All 14 weeks were up
in all ten cases. One order a side costs a seventh of the gain and a third of the swing. September +$103 a day, October +$125, November +$110, December +$84
(second line). Changing one thing at a time
(hourly and 4-hour markets) hardly matters, so nothing is tuned to these days: a gap of 3c earns +$102 a day, 5c +$79, 8c +$43; selling already 1 to 2c under the
fair price earns the same with a fifth less swing; long shots from 15c on add $10 a day; holding to the end costs a third of the gain. Bigger stakes add little, because there are not more shares at those prices. In reality others want the same shares: what part of them our bots
get is what the paper run has to show. Bot v9 trades all of these markets from one $1,000 balance, v9b with $100 to $300 a buy, v17 with one $20 order a
side and v17b with $50 (both with resting orders in the noon markets, see below).

## The fee before 21 November

Found on 22 December: every past-trade test in this file charges 1 %, but until 20 November 2026 (23:59 UTC) all crypto markets cost 7 % (7c·p·(1−p) a share, 1.75c at 50c). So
only the days since 21 November show today's conditions. The rules of the calm family again (`calmfee.py`, $20, one order a side, plain dollars a day, coin price 1 s old):

| rule | 17 Sep - 20 Nov with the 7 % of then: first / late / against / hardest | 21 Nov - 20 Dec (30 days, 1 %): first | 2 s late | against the last taker | hardest |
| --- | --- | --- | --- | --- | --- |
| v17 | +128 / +45 / +106 / +23 | +147 (± 36) | +69 (± 36) | +143 (± 70) | -3 (± 47) |
| v19 | +128 / +43 / +114 / +22 | +178 (± 33) | +97 (± 38) | +161 (± 72) | +35 (± 46) |
| v22 | +144 / +58 / +126 / +30 | +168 (± 34) | +120 (± 44) | +149 (± 67) | +21 (± 54) |
| v25 | +140 / +43 / +118 / +27 | +194 (± 31) | +132 (± 44) | +157 (± 63) | +40 (± 41) |
| v28 | +166 / +75 / +145 / +31 | +171 (± 45) | +122 (± 54) | +113 (± 80) | -30 (± 60) |

The picture stays: good when first, half of it when late, about zero in the hardest test, and the rules that listen to the market (v19, v22, v25) are the safer ones. The week since the exchange
switch (14 to 20 December) is no worse than the weeks before it. All other tables that reach back before 21 November flatter by the difference in the fee.

## Is it our edge or the takers'?

The tables above only contain offers that somebody wanted. Clever takers may have picked the good ones, so here is the opposite case: the
last taker traded against what our rule says, and we pay his price plus a cent of spread. Offers 4c or more under the fair price, held to
the end, cents a share, Bitcoin's direction taken out (hedge booked at the price right after the trade):

| market | our price 1 s old | 3 s old |
| --- | --- | --- |
| Bitcoin, strikes at every full hour | +5.6c (t 5.7) | +4.9c (t 4.8) |
| Ether, strikes at every full hour | +3.8c (t 2.4) | +0.6c (t 0.3) |
| Bitcoin and Ether, strikes at noon, 1 Nov - 20 Dec | | +7.5c (t 3.9) |
| Bitcoin / Ether / Solana, strikes at noon, 21 Sep - 31 Oct | +1.8c / +5.6c / +7.0c | +1.3c / +5.0c / +5.5c |
| Bitcoin hourly windows, before / since 18 Nov | +3.2c (t 6.4) / +2.3c (t 2.9) | +2.3c (t 4.5) / -0.1c |
| Ether hourly windows before, Solana's since 18 Nov | +4.2c (t 6.0), +3.1c (t 2.6) | +2.5c, +1.0c |
| Bitcoin 4-hour windows | +3.1c (t 4.8) | +2.4c (t 3.6) |

So the edge is ours as long as our price is fresh. Underdogs in the 4-hour windows and in Bitcoin's noon strikes earn nothing this way.
In Bitcoin's 15-minute windows it fails: every offer in our own recordings of 18 to 21 December that was 4c or more under our fair price
lost 3 to 5c a share. There the market is right and we are wrong.

## Resting orders

Far under the fair price nobody has to be fast. Test: a bid 5c under our fair price (1 s old) on both sides, filled only when a real taker
sold at least one tick cheaper, and only as many shares as he sold, $20 a minute and side; then offered 2c over the fair price until a taker pays more than that.

| strikes at noon, 10 minutes to 3 hours left | fills a day | earned a share | a day |
| --- | --- | --- | --- |
| Bitcoin and Ether, 1 Nov - 20 Dec | 20 | +5.2c (t 4.4) | $24 |
| Bitcoin, 21 Sep - 31 Oct | 8 | +4.5c (t 3.5) | $9 |
| Ether, 21 Sep - 31 Oct | 7 | +3.3c (t 2.3) | $5 |
| Solana, Oct - Dec | 1 | +7.5c (t 2.0) | $2 |

$50 an order earns $40 a day in November and December, $150 an order $68. Margins of 4 to 8c all work. The danger of resting orders is that they are late: when the coin jumps, somebody faster takes them. If an
order stays one second too long, that costs $1 to $3 a day in the noon strikes, but $55 a day in Bitcoin's hourly windows, $460 in its hourly strikes and
$360 in its 15-minute windows, more than the orders earn there. Two check bots showed the same live (v12s in the hourly strikes, v12w in the hourly and 4-hour windows, 7c under
the fair price): within half an hour 25 of 36 and 18 of 36 fills were orders that somebody faster took because our price was late, and they lost
$42 and $23. Both are retired.

Selling by a limit order 2c over the fair price instead of into the bid also makes the noon rule (v5) better: +8.1 % a buy instead of +4.8 %
(Nov - Dec), +7.8 % instead of +5.1 % (Bitcoin, Sep - Oct), +11.0 % instead of +8.1 % (Ether). In the hourly markets it does not.

### From 12 hours before noon on

`LeadFair` now reaches 12 hours ahead (tables fitted before November). On the trades of 1 November to 20 December it is a better guess than the
market's own price at every distance (log loss 3 to 6 hours before noon 0.2462, the price 0.2507; 6 to 12 hours 0.2588 and 0.2598), and the same
rules pay there. Bitcoin and Ether, at most $20 a buy and no more than the real taker's size, direction taken out:

| hours before noon | buy 4c+ under the fair price, sell into the bid | ... sell by limit order 2c over it | bids 6c under it, sell 2c over it |
| --- | --- | --- | --- |
| 0.25 - 3 | +6.4 % (t 5.8), $13 a day | +9.7 % (t 5.4), $19 | +13.2 % (t 4.5), $20 |
| 3 - 6 | +4.0 % (t 2.5), $5 | +8.4 % (t 4.2), $11 | +10.0 % (t 3.1), $8 |
| 6 - 12 | +3.6 % (t 1.8), $6 | +7.1 % (t 3.0), $12 | +8.8 % (t 2.6), $12 |

3 to 12 hours, by parts: November +7.6 %, December +7.7 %; Bitcoin +7.9 %, Ether +7.2 %; favourites +4.1 %, underdogs +23 % (176 buys). 12 hours to
3 days before noon nothing of this works.

### One order a side, sold to anybody who pays the fair price

The trades of 1 November to 20 December once more, one after the other with one book of positions and with real sizes: a taker who buys ten shares takes
ten of ours, a buy is no bigger than what the real taker got, Bitcoin and Ether, 12 hours to 15 minutes before noon (`noonseq.py`):

| version | earned a day | swing (sd) | days up | worst day | without the coins' direction |
| --- | --- | --- | --- | --- | --- |
| v14: $20 an order, up to $100 a side, sold only 2c over the fair price | +$51 | $146 | 74 % | -$454 | +$36 (t 4.3) |
| v16: $20 an order and a side, sold into any bid that pays the fair price, or by limit order 2c over it | +$39 | $43 | 84 % | -$39 | +$30 (t 10.6) |
| v16b: the same with $50 | +$66 | $83 | 78 % | -$98 | +$52 (t 9.6) |
| v16c: the same with $100 | +$97 | $157 | 80 % | -$342 | +$76 (t 8.0) |

These numbers assume that we are first at an offer or a bid that a real taker took. If we only get to act on the next trade of the kind, two seconds later or
more, and only when it is still good: v14 +$36, v16 +$22 (72 % of days up, worst day -$100, t 7.0), v16b +$37, v16c +$50. The truth should lie between.

Two changes make the difference: more than one order on a side only buys more of what the market keeps disagreeing with, and waiting for 2c more
leaves half of the money in until the end. v16 needs $110 on a normal day and $300 at most, v16b $250 and $720. All eight weeks were up. On September and
October (last three hours only, not used to choose anything) one order a side earned +14.9 % of the money put in (t 7.8), cautious +12.6 % (t 6.0), Solana
October to December +15.9 % (t 3.8). The sellers to our bids were 572 different traders, the ten biggest of them 29 % of the shares. A hedge on perpetuals
costs 40 to 70 % of the gain. An option market's volatility (Binance BVOL) does not make the fair price better.

In the hourly strikes and windows one order a side changes little: a tenth less gain, a quarter less swing.

Bots: v12 (bids), v13 (buys), v14 (both), v16, v16b, v16c (both, one order a side: `side_usd`). Bot v15 has everything that passed in one balance: resting
orders in the noon markets (`rest_kinds`), v9's rule in the strikes at every full hour and in the hourly and 4-hour windows, at most $60 a side. v15b does it
with $50 to $150 a buy.

On paper (`slowrest.py`) a resting order is filled by a real trade at a worse price than ours, by a trade at our price once everybody who was there
before us is served, or by an offer that appears at our bid; and it is taken whole when our fair price moves past it before we could cancel
(`source` of the fill: `through`, `queue`, `crossed`, `late`). It needs the live feed: without it no orders rest.

## The usual gap

What we always disagree on with a market, the market is usually right about; what pays is a gap that has just opened. So `usual` takes a share of our usual gap
(our price less the middle of the book, mean of the last five minutes without the newest three seconds) out of the fair price before a bot looks for bargains and
for sales. All slower markets together, one $20 order a side, 17 Sep - 20 Dec, sold from 1c under the fair price on (`seqadj.py`; past trades instead of the middle):

| our price less | limit | first at every offer: a day, swing, days up, worst day | always 2 s late (price 3 s old) |
| --- | --- | --- | --- |
| nothing | 4c | +$107, 75, 98 %, -$70 | +$45, 63, 78 %, -$128 |
| half of the usual gap | 3c | +$110, 61, 96 %, -$20 | +$43, 56, 81 %, -$90 |
| half, $50 an order | 3c | +$147, 96, 98 %, -$74 | +$67, 94, 78 %, -$111 |
| nothing, $50 an order | 4c | +$156, 131, 91 %, -$116 | +$74, 110, 80 %, -$218 |

About the same money with a fifth less swing. The whole gap taken out costs money here (+$88), in short windows it helps (next section). At noon with limit orders
it changes little. Bots v19 ($20) and v19b ($50) are v17 with half of the usual gap out and a limit of 3c.

## How old our price may be, and from which gap on

All tests of the slower markets above used the coin's price of three seconds before the trade, to be on the safe side. The live bots see it within a second. All
slower markets together, one $20 order a side, 17 Sep - 20 Dec, sold from 1c under the fair price on, dollars a day (swing) (`calm2.py`):

| rule | price 3 s old | 2 s old | 1 s old |
| --- | --- | --- | --- |
| **first at every offer** | | | |
| v17: 4c under our price | +113 (77) | +135 (76) | +158 (75) |
| v19: 3c, half of the usual gap out | +117 (64) | +140 (64) | +164 (60) |
| v22: 2c, half of the usual gap out | +128 (64) | +152 (63) | +173 (63) |
| **always two seconds late with the order** | | | |
| v17 | +45 (63) | +52 (66) | +58 (70) |
| v19 | +43 (57) | +52 (57) | +62 (56) |
| v22 | +54 (68) | +68 (71) | +81 (67) |
| **against the last trader** | | | |
| v17 | +82 (128) | +120 (126) | +161 (125) |
| v19 | +86 (111) | +144 (125) | +184 (120) |
| v22 | +90 (118) | +153 (132) | +210 (115) |

"Against the last trader" is the hardest test: buy when somebody has just *sold* that side, a cent over his price, so no clever trader picks the moment for us. With
a price one second old v19 and v22 (first in line) had no losing day in the 95. Every second of age costs about $23 a day, so a fresh price matters here too, but
unlike in the short windows the rule still earns with an old one. The live bots' price is 0.1 to 0.2 seconds old (`age.py`: the price in the tape against Binance's
seconds), plus a quarter of a second between looks and 0.3 seconds for the order, so the column "1 s" is the one that counts for them. $50 an order with a price one second old: v19 +$218, v22 +$233 a day, two seconds late +$93 and +$116.

With the old price the rule seemed to have two weak spots: buys right after the coin had moved against them (+1.8 % of the money, first at every offer, and -1.6 %
against the last trader) and markets with more than 20 trades in five minutes (+5 % and +1 %). Both were the old price, not the market. With a price one second
old the same buys earn +6.8 % and +7.6 %, those in busy markets +7.1 % and +6.8 % (`cutopp.py`). So the settings made for them, `coin_min` (what the coin's last five
seconds must have added to the fair price) and `busy_edge` (the gap asked for in busy markets), are a safety net for a bot whose price is late: v21 ($20) and v21b
($50) take 2c in quiet markets and 4c in busy ones and never buy against the coin's last move. v22 and v22b take 2c everywhere. If v21 earns more a dollar than
v22, our price is older than we think.

A limit on the net bet on all coins together (`portall.py`) does nothing that smaller orders don't do. Stakes that grow with the gap neither: more money, but as
much more swing. Taking out all of the usual gap instead of half of it, and selling at the fair price instead of from 1c under it on, makes the rule calmer
without costing anything (2c, $20, price one second old, $ a day and its swing): first at every offer +$179 (62; v22: +$173, 63), always two seconds late +$80 (54;
+$81, 67), against the last trader +$223 (119; +$210, 115), worst day when late -$56 instead of -$113. Since the new exchange, when late, +$61 instead of +$31.
Bots v25 ($20) and v25b ($50). How far the usual gap looks back (5 minutes to an hour) makes no difference here.

The tests above buy from 30c on, the bots from 15c on. At the bots' own settings (15 to 95c, $20 an order, price one second old, 95 days, `livecfg.sh`), dollars a day:

| bot | first at every offer | always 2 s late | against the last trader, a cent over his price |
| --- | --- | --- | --- |
| v17 | +187 | +79 | +250 |
| v19 | +204 | +92 | +288 |
| v22 | +202, no losing day | +118, 91 % of days up, worst -138 | +332 |
| v25 | +215, no losing day | +109, 94 %, -98 | +345, 95 %, -107 |
| v25b ($50) | +274 | +149 | +784 |

A cent is not the spread everywhere. In the live books it is 1c in Bitcoin's and 2c in Ether's hourly windows, 3 to 4c in those of Solana and XRP, 2c in the noon strikes and
6 to 12c in the hourly strikes (`spreads.py`). With those spreads the last column is +$171, +$187, +$202 and +$206 a day (v17, v19, v22, v25), and only +$37 to +$55 when also two seconds late
(`oppreal.py`). A quarter to a third of the day's profit falls between 9 and 12 in the morning in New York (`hours.py`).

## The harder test: every offer in the live books

Past trades of takers contain only the moments in which somebody wanted an offer, and those traders pick their moments well. The harder test takes every offer that stood in a
recorded book, wanted or not.

**Bitcoin's short windows, once a second** (our own recording of 17 to 21 December, 1,502 windows, `books15.py` and `books16.py`). On past trades the calm rule earned about $520 a day in the 5-minute
windows. On every offer it loses, at every setting. Dollars a day, 4c, one $20 order a side, the coin's price of the second before:

| 5-minute windows | bought in the same second | 1 s later | 2 s later |
| --- | --- | --- | --- |
| sold at the fair price less 1c (the fee of 0.05 a second time) | -546 | -783 | -690 |
| ... with the futures' lead (`futures=1`) | -128 | -463 | -415 |
| held to the end | +4 | -322 | -161 |
| ... with the futures' lead | +114 | -267 | -321 |
| ... with the futures' lead and the usual gap out | +288 (t 2.8) | -89 | -247 |

So only somebody who acts within the second earns there, and he has to win the race for the good offers: those that are still there a second later are the bad ones. The
middle of the book is 1 to 1.5c below what was paid five seconds after a buy that came one second late.

**What is left at the end counts at its real result.** The first version of the tests below valued shares that nobody had bought back by the last look, a minute before the end, at our own price. That flatters: what is left is just
what nobody wanted at our price. They now count at the market's real result, or at the middle of the book (`endval.py`). All numbers here are without the coin's direction and in % of the money.

**The futures' lead.** Binance's futures run a second or two ahead of the coin's own price. In the night of 22 December the coin followed 34 to 46 % of the futures' lead (ln(future / coin) less its mean of the last five minutes) within a second and 66 to 80 %
within five (Bitcoin and Ether; Solana and XRP half of that). `futures=1` moves the coin's price by all of it before the fair price is worked out. On every live offer of that night (tape, 04:33 to 11:00 UTC, `endcheck.py`, `endcheck2.py`; the
direction taken out with the futures' price of the moment after the buy, because the move the futures announce is not luck), leftovers at the result | at the middle of the book:

| | our price alone | with the futures' lead |
| --- | --- | --- |
| 5- and 15-minute windows, 4c, usual gap out (v18c, v20) | -1.4 (± 1.5) \| +0.3 (± 0.9) | +1.0 (± 1.9) \| +2.8 (± 1.4) |
| ... five seconds later | -7.7 (± 4.7) \| -3.3 (± 3.8) | -4.9 (± 4.4) \| -1.3 (± 3.4) |
| 5- and 15-minute windows, 4c, plain price (v18) | -0.9 (± 1.9) \| +0.2 (± 1.6) | +0.2 (± 2.1) \| +1.4 (± 1.8) |
| slower markets, v17 / v22 / v25 | -2.8 / -4.1 / -3.9 | -0.2 / -2.7 / -5.1 (each ± 2.5 to 9) |

So it helps by about two points where speed counts, but the short windows of Ether, Solana and XRP are no gift either: about zero at once, a loss five seconds later. On past trades of the slower markets since 18 November (`pastfut.py`, `pastfut2.py`,
Bitcoin and Ether) five rules together earn 6 % more dollars with it when first at every offer, the same when two seconds late and 7 % more against the last trader. The lead is worth only half a cent there. Bots v18e and v20c (v18c and v20 with it),
v29 and v29b (v25 and v25b with it).

**The slower markets, every five seconds** (tape of the live bots, 22 December 04:33 to 11:29 UTC, `slowends.py`), $20 an order:

| | v17 | v28 (v17 from 2c on, sold at the fair price) | v19 | v22 | v25 |
| --- | --- | --- | --- | --- | --- |
| at once | -1.2 (± 9.6) | +1.2 (± 6.2) | -4.2 (± 7.9) | -1.7 (± 4.5) | -3.2 (± 2.5) |
| five seconds later | -2.2 (± 7.4) | +1.1 (± 8.4) | -8.4 (± 7.1) | -4.2 (± 6.0) | -5.3 (± 3.1) |
| at once, leftovers at our own price | +6.5 | +6.3 | +3.1 | +2.0 | +0.1 |

About zero, and too little to decide. It was a poor night for the rule in every test: on the trades of takers in the same markets and hours the kindest one (first at every offer, `compare.py`) gives v17 +$22, v19 -$11, v22 -$24 and v25 -$75 with the
direction, two seconds late +$36, +$5, +$19 and +$35; the last month's average for these hours is +$28, +$34 and +$36 (v17, v19, v25), with a swing of $36 to $117 from night to night (`nighthours.py`). Bought right where a taker had bought, a share was
worth 1 to 2c less than its cost five minutes later that night, just like every other live offer (`entrycheck.py`).

Three hints for later, from this one night only:

* **The more a rule listens to the market, the worse it does on live offers** (`tight.py`, books at most 2c wide, 2c): our own price +2.8 (± 4.6), half of the usual gap out -2.4 (± 2.4), all of it -2.6 (± 0.8). With all of it out the rule sells at
  about the middle of the book and pays the spread each time. On past trades there is little between them, and in December the listening rules did better (hardest test: v19 +$37, v25 +$36, v17 -$12, v28 -$43 a day).
* **Wide books and big gaps lose** (1,893 offers of 3c or more that could be bought half a second later, `gapstudy.py`): in books up to 4c wide they were worth 3.5 to 5c more than their cost at the end, in wider ones (the hourly strikes) 3c less; gaps of 6 to 10c
  lost 9c (t -5). Bot v30 (v28 with `spread_max=0.02`) leaves the wide books out: +2.8 (± 4.6) at once in that night. No limit on the gap: on the past trades of 95 days leaving out gaps over 6c costs v28 a sixth of its profit when first ($223 to $185 a
  day) and a quarter in the late and hardest tests (`calm3.py`); leaving out the hourly strikes costs $20 a day.
* After somebody sold, the ask really is his price plus the usual spread (middle value 0.0c off), but the moments in which it is still cheap are the worse ones by 1 to 4c. So "against the last trader" flatters a little too.

**Days ahead, once a minute** (books recorded from 22:57 to 10:33 UTC, `bookfair.py`, `bookrule.py`): v27 -1.4 % and v23 -2.3 % of the money without the direction, not the +4 to +5 % of the past trades.

So the tables on past trades in this file are the upper end of what to expect. The bots' own fills and a longer tape decide: after about three days the tape alone tells +5 % from nothing. v28 did best here, but it is the
weakest in the hardest test on past trades (against the last trader, two seconds late, with the spreads of the live books, since 18 November: -$11 a day; v17 +$10, v19 +$33, v22 +$36, v25 +$39).

## The first day on paper: 22 December

Half a day of the bots' own fills (04:33 to 17:10 UTC, 19,000 of them), judged in three ways. `settled.py`: what each bot made in the markets that have ended, plain and without the coin's
direction. `laterslow.py`: what a bought share was worth 30 seconds, 5 minutes and 30 minutes later (middle of the book, less price and fee, the coin's own move taken out): if our price knows
something, the market comes to it. `latefills.py`: where our limit orders lay in the real book when the simulator filled them.

**A mistake in the simulator, corrected on 22 December.** An order counts as taken by somebody faster ("late") when the fair price has moved past it before the cancel arrives. The desk used our plain
price for that, also for the bots that take the usual gap to the market out of it (`usual`): v19, v21, v22, v25, v29 and their $50 versions. Their bids lie near the market's price; where our plain
price was lower than that, they were "taken" at once, although nobody sold: 229 bids, in the middle 4c behind the best real bid, worth 4.4c more than they cost five minutes later. About $300 of v25's
profit and $690 of v25b's came from such orders. Now an order is late only against the price its own bot goes by, and only when no better order stands in front of it in the real book. The
bots that go by our plain price were not affected: of their 169 late orders nine had better ones in front, and they lost 0.5 to 7c a share, as late orders should. The affected
bots stopped; v31, v32 and v33 (the rules of v19, v22 and v29, $20 an order) start with a clean record. The tests on past trades (`noonseq.py`, `alls.py`) never used this desk.

**Short windows: lost.** All eight bots of the calm rule in 5- and 15-minute windows of Ether, Solana and XRP (v18 to v18e, v20 to v20c) are down: $42,300 put in, -7.5 % (± 1.5) plain, 2.1 % (± 0.7) of it even without the
direction. Others have been faster than us in Bitcoin's windows all along; in those of the small coins they are too. Stopped. v10 and v11 (4c, sold at the fair price, up to five buys) stay for now: +1.9 % (± 4.0).

**The calm rule in the slower markets: nothing to see yet.** Bought shares were worth this much five minutes later, in cents, while our price said +2.2 to +4.3:

| v13 | v17 | v19 | v21 | v22 | v28 | v30 |
| --- | --- | --- | --- | --- | --- | --- |
| +0.2 (± 0.3) | +0.1 (± 0.7) | -0.1 (± 0.3) | -0.7 (± 0.4) | -1.0 (± 0.3) | -0.9 (± 0.2) | -0.9 (± 0.3) |

The market did not come to our price: what a 2c gap loses is half the spread and the fee. From 3 to 4c on it is about even. Held for half an hour or to the end v13 (4c, noon markets only) was worth +1.4 (± 0.5).

**Noon** (17:00 UTC, Bitcoin near 45,370, Ether near 1,470): v12 +$320, v12b +$469, v13 +$172, v14 +$229, v14b +$189, v16 +$15, v16b +$41, v16c +$81, v9b +$141. Most of it is one bet: that Bitcoin stays between 44,000 and 46,000 (and above 44,000) and Ether between 1,400 and 1,500. One draw, no proof. v17 -$5, v28 +$19, v30 +$20.

## Two days on paper: what lost on 23 December

v10, v10s and v9b lost their whole $1,000 within a day, v11, v28 and v30 most of it. 53 hours of the record (22 December 04:33 to 24 December 09:13 UTC: 20,561 buys, 1,500 markets
with a known end) say why (analysis-data `analysis/1224-slowcheck`).

**The loss sits in one place: the side that is behind, in Up/Down windows.** Finished positions of the calm rule (v17, v28, v30 to v33) and of v9, v9s and v15, result per dollar put in:

| | the side that leads (50c and more) | the side that is behind |
| --- | --- | --- |
| hourly windows, 4 coins | +1.3 % (± 1.5) | **-12.9 % (± 5.1)** |
| 4-hour windows, 4 coins | +0.9 % (± 1.6) | **-27.0 % (± 6.5)** |
| strikes at every full hour | 0.0 % (± 3.0) | +17.2 % (± 11.7) |
| noon | +1.7 % (± 2.0) | -5.7 % (± 7.9) |

- 23 December was a day of moves that led nowhere: by the minute the coins moved as much as our price expected, but over an hour only half as far (squared move 0.5 to 0.6 of the expected).
  Offers that looked 4c cheap after a jump were not, because the coin came back, and sides that were behind stayed behind.
- On that day the market's middle was the better price (weight of our difference to it: -0.5 ± 0.3 in the 15-minute windows; +0.4 ± 0.3 over all 53 hours).
- **15-minute windows: a rule without an edge.** On every offer of the 53 hours it comes out at -0.9 % (± 2.8). v10 turned $37,000 over in 40 hours on a balance of $1,000: 2.6 % lost on
  that is the whole balance. Same answer as from v18 and v20 two days before.
- **v9b was too big.** Same rule as v9, $100 to $300 a buy, up to $870 on one coin and hour. v9 is at +$47, v9s at +$184, v9b lost $410 in one hour and $933 in all.
- **Selling at our fair price costs money in windows**: 3,810 early sales brought 1.7c a share (± 0.8) less than the shares paid at the end (15 minutes -2.9, hourly -1.6, 4 hours -3.7; strikes
  +3.1). A bid at our fair price means that the market thinks more of the share than we do.
- The hourly windows were the only market that lost money in the hardest test on past trades (against the last taker, 2 s late), both sides. Live agrees with that test, not with the kinder ones.

**What holds up**, in all four tests on the trades of 21 November to 20 December ($20 an order, 4c, held to the end) and in the 53 hours: strikes at every full hour on either side, and the side that
leads in the noon markets and in Bitcoin's 4-hour windows. These parts together are v34 ($20) and v34b ($50):

| v34 | $ a day | days up | worst day |
| --- | --- | --- | --- |
| first at every offer | +67 (t 4.9) | 80 % | -57 |
| always 2 s late | +49 (t 3.9) | 70 % | -107 |
| against the last taker | +65 (t 4.3) | 80 % | -72 |
| against and 2 s late | +19 (t 2.0) | 60 % | -169 |

- The parts were chosen on this month, so the month flatters them. Still: every week is up in the first three tests (hardest: all but one), and without
  the three best days two thirds of the profit remain (hardest: half).
- The real bot code on the live books of the 53 hours (`realbot.py`; the same harness gives v8w +$1,124 to +$1,322, live it made +$1,265): v34 +$904 to +$1,044, by day +895, +90, +58. Most of it is
  Bitcoin's direction on 22 December: without it the long shots are between -11 % and +25 % (± 20 to 28).
- Can a day of moves that lead nowhere be seen coming? Not from the coin: after a move of the last 1 to 60 minutes Bitcoin and Ether come back or go on by less than 2c on a share at 50c, except
  after the largest 1.4 % of moves, which go on a little (two years of minutes, `coin.py`). And on the past month's trades it made no difference to these buys whether the coin had just moved
  towards our side or away from it (`with.py`).
- First hours live, 24 December 4:45 AM to 12:20 PM in New York: v34 -$70 on 43 buys, v34b -$147, v8w -$88, most of it between 10 and 11 AM. No buy against the rule, nothing sold early.

## Four days on paper: the side that is ahead, held to the end

28 more hours (24 December 09:13 to 25 December 13:06 UTC, 298 markets with a known end) that no rule had seen. Scripts: `analysis-data`, `analysis/1225-judge`. Every offer the bots took
counted once a market, side and five minutes, held to the end, cents a share (± one standard error, clustered by end):

| | first 53 hours and since, together | since 24 December only |
| --- | --- | --- |
| **side that is ahead (50c or more)** | **+6.0c (± 1.8), +8.3 % of the price** | **+8.5c (± 2.7), +11.3 %** |
| hourly windows | +4.2 (± 2.6) | +5.7 (± 4.0) |
| 4-hour windows | +8.2 (± 3.6) | +10.0 (± 4.3) |
| strikes at every full hour | +0.7 (± 2.0) | +6.0 (± 2.6) |
| noon (3 ends) | +18.8 | +18.9 |
| side that is behind | −0.6c (± 1.6) | +1.5c (± 3.2) |

- The side that is ahead was up on each of the four days: 22 December (Bitcoin up 3.6 % with a swing of 10 %) +3.9c, 23 December (moves that led nowhere) +10.0c, 24 December (Bitcoin up 4.6 %) +6.1c, 25 December until 8 AM +10.0c. The side that is behind swung between −7.0c and +7.9c.
- The hourly windows came back: the calm bots made good a part of what they had lost (v15b +$727, v9 +$454, v28 +$397, v15 +$385, v17 +$353 since Thursday morning). So "their loss sits in the side that is behind" was right about 23 December, but it was that day more than a law.
  Only the 4-hour windows' side that is behind lost in both parts (−27 % and −62 %).
- **Selling at our fair price cost money again**: 3.1c a share (± 2.4) against holding to the end, after 1.7c (± 0.8) in the first 53 hours. v32 lost its last $1,171 that way; its buys, held to the end, would have made $642.
- The real bot code on the recorded books (`realbot25.py`), $20 an order, 4c, first 53 hours | 28 new hours, at once and 5 s late:

| rule | first 53 hours | 28 new hours |
| --- | --- | --- |
| **ahead only, all four kinds, held (v35)** | **+271, +313** | **+259, +128** |
| the same, $50 an order (v35b) | +531, +679 | +566, +191 |
| the same, sold at our price | +85, +93 | +56, −33 |
| the same from 3c on | +198, +237 | +221, +146 |
| the same from 2c on | −97, +193 | +466, +333 |
| v9 | +373, +218 | +268, +50 |
| **v9 held to the end (v9h)** | **+648, +347** | **+459, +312** |
| v34 | +1,044, +904 | +39, −105 |
| v8w | +1,322, +1,124 | −4, −192 |

- On the trades of 21 November to 20 December the side that is ahead, held to the end, made +$63 a day at every offer (t 4.4, 77 % of days up), +24 two seconds late, +17 against the last taker and −1 in the hardest test. That is less than live so far, and four days are few. v35 is the calmest of
  these rules (its worst hour cost $41, its cash never fell under $790), not a proven one.
- v11 holds nothing, v32 and v33 are out of money: they leave. v9h, v35 and v35b come in their place (25 December).

### The fifth day (until 25 December, 18:30 UTC): v9h leaves again

v9h lost $421 of its $1,000 in its first five hours. All four coins moved the same way in the hours that ended at 11 AM and noon in New York, each time against it. It had $223 on the first of these ends and lost all of it,
and $417 on the second and lost $242. `max_end_usd` counts every coin by itself, but four coins that move together are one bet. And the side that is behind, 220 of the 265 offers of that morning, is the half of the rule that earns nothing. v35 lost $33, v35b $54.

What each bot bought in all five days, held to the end, and what its early sales changed:

| | side that is ahead | side that is behind | early sales against holding |
| --- | --- | --- | --- |
| v9 | +8.0 % (± 3.9) | −10.3 % (± 11.6) | +$47 |
| v9s | +10.1 % (± 3.8) | −7.0 % (± 12.7) | −$214 |
| v15 | +9.0 % (± 5.7) | −5.7 % (± 11.2) | −$445 |
| v15b | +8.5 % (± 7.3) | −8.0 % (± 12.1) | −$832 |
| v17 | +5.8 % (± 5.9) | +5.0 % (± 13.1) | −$878 |
| v17b | +7.5 % (± 6.8) | −7.6 % (± 12.7) | −$1,037 |
| v28 | +7.3 % (± 3.8) | +2.4 % (± 10.5) | −$2,072 |
| v30 | +10.8 % (± 4.7) | −5.7 % (± 13.9) | −$1,425 |
| v31 | +0.8 % (± 4.8) | +3.8 % (± 13.9) | −$1,130 |
| v34 | +8.1 % (± 9.3) | −36.9 % (± 19.8) | |
| v8w | +2.8 % (± 5.8) | +45.8 % (± 35.5) | −$164 |

- The bots buy mostly the same offers, so these rows are one result seen many times, not eleven. Every offer counted once: ahead +6.3c a share (± 2.1, 66 % of the ends up), behind −0.9c (± 1.9, 40 % of the ends up).
- **Most of what v28, v30 and v31 have lost went into early sales.** They are also an insurance: on that one morning they saved v9 about $400 against v9h. On average the insurance costs more than it pays.
  It is free only if a buyer has to pay 4 to 6c more than our price: v35 on the recorded books with `exit_edge` 0.04 +346, +375 and +211, +104, with 0.06 +345, +366 and +244, +149, held +317, +387 and +287, +148 (at our price +111, +142 and +54, −33). That is no gain either, so v35 keeps holding.
- **One hour, one bet:** the new setting `all_end_usd` limits what a bot has in the markets of all coins that end together: $160 for v35, $255 for v35b. On the recorded books that costs nothing: v35 +317, +387 instead of +271, +313 in the first 53 hours and +287, +148 instead of +259, +128 since;
  v35b +439, +621 instead of +531, +679 and +545, +282 instead of +566, +191. With $105 v35 makes a sixth less. v9h with $105 makes +92, +103 instead of +648, +347: most of its paper profit came from single hours with a lot of money on them.
- The recorded books are kinder than the real thing when it is hectic: they have one look every 5 seconds, and v9h's rule loses $73 to $187 on them that morning, not $421.
- v9h and v30 (out of money) are stopped: they buy nothing more and leave when what they hold is settled.

## Every trade of five days: what is left of the rules (26 December)

All 34,242 buys of these bots from 22 December, 04:33 UTC, to 26 December, 12:43 UTC, and every chance on the recorded books of these days (9,024 offers at least 2c under our price, one per market,
side and five minutes). Scripts: `analysis-data`, `analysis/1226-everytrade`. A chance counts as real when the market's price came our way in the 15 minutes after it, the coin's own move taken out:

- **Gaps under 4c are not real**, in no kind of market.
- **From 4 to 5c on they are real in one place only: the side that is ahead (50c or more) in the 1-hour windows (+4.3c after 15 minutes, t 3.6) and in the 4-hour windows (+4.4c, t 3.2; +9.0c at the end).**
- At noon and at the strikes of every full hour the side that is ahead gets nothing: that half of v35 and v35b is why they lose.
- **Selling at our fair price costs a little, about 1.5c a share** once the coin's own move is taken out (5,496 early sales, `sales.py`: worth +1.2c more after 15 minutes, t 1.8, +1.5c after 30, t 2.1; shares under
  50c +3.1c, t 4.7). In plain dollars it goes both ways, because it is a bet on the coin turning back: 22 to 26 December −$9,395, +4,598, −4,599, +2,418, +558, together −$6,905 for 26 bots (results known for 86 % of
  the positions). It cost v28, v30, v31 and v32 $900 to $1,300 each and saved v9 and v15b about $1,000 each. For the side that is ahead in the 1-hour and 4-hour windows holding is clearly better (v36 on the books +394, +482, sold
  +162, +125), for the long shots it is the same.
- **v8w lives from its long shots.** Its rule on the books: strikes bought at 5 to 30c +$1,226 (5 seconds late +$967), everything dearer nothing. Most of it came on 22 December, when Bitcoin ran. Bigger gaps
  don't help it (6c +485, +2; 8c +14, −94). On the trades of the past month the long shots at 15 to 30c made +28 % of the money (t 1.3): likely, not proven.
- **v12b can lose everything in one noon.** Its four noons so far: +469, +103, −260, +514. On 50 past noons its worst one costs $378 to $1,444. v16b has the same idea with smaller orders and sells sooner: +57 to +67 a day, worst noon
  −50 to −112 (t 6.0 and 6.6).

What comes of it (real bot code on the books of 22 to 26 December, at once | 5 seconds late, $1,000 at the start):

| rule | result | |
| --- | --- | --- |
| **v36**: only the side that is ahead in 1-hour and 4-hour windows, from 5c on, held | +394, +482 | with `grow` +380, +571 |
| **v8l**: v8w's shares at 5 to 30c, held | +1,288, +1,037 | by day +1,083, +79, −15, +15, +126 |
| **v37**: both on one balance, $160 at most on one end | +1,491, +1,361 | by day +1,222, +166, +12, +47, +44; its cash never fell under $890 |

The two halves of v37 win at different times: the side that is ahead in calm hours, the long shots when a coin runs. By the hour there is next to no link between them (h3b against v8w 0.0 in these five days, -0.02 to
+0.10 on the trades of the past month), so on one balance they swing less: half h3b, half v8w would have cut h3b's deepest fall from $962 to $547, on the past month by about half.

New settings: `by_kind` can name other prices and another `edge_min` for a kind of market (`kind:from:to:coins:lowest:highest:edge`), and `grow=1` lets all the dollar settings move with the balance, so a bot bets a fixed share of
what it has and never runs dry.

Stopped on 26 December, because they repeat another bot or because their rule has no hope (the reason of each is in its description on the dashboard): v1 to v3, v4, v4c, v5, v5s, v6, v7, v8, v9s, v12, v13, v15, v15b, v16, v17, v17b, v28, v31,
v34, v34b, v35, v35b, v23, v23b, v27. Still running: v4b, v5h, v8w, v9, v12b, v14, v16b, v16c, v24, v26 and the three new ones.

### The other coins with a bet that follows the gap (30 December)

What was found for Bitcoin's hours (`docs/strategies.md`, "The bet follows the gap") holds for the others on past trades: a growing bet on the side that is ahead, in an hour only its last 40 minutes. Hedged results, September to 17 November | 18 November to 20 December:

| windows | Bitcoin | Ether | Solana | XRP |
| --- | --- | --- | --- | --- |
| 1 hour | see there | +5.1 % (t 6.0), +3.9 % (t 2.9) | +3.9 % (t 2.7) | +7.4 % (t 5.9) |
| 4 hours | +4.3 % (t 5.5), +2.7 % | +3.4 %, +1.0 % | +3.2 % | +3.9 % |

- **v38** has all of it on one balance: from 3c on, 15 % of the Kelly stake, $250 at most, $300 at most on everything that ends together (the coins move together). $1,000 became about $14,200 in 76 past days (hedged +3.9 %, t 5.4; deepest fall 18 %).
- **Not proven:** its real code on our own books of 22 to 30 December (`real38.py`, best offer only, 5 s late) made +$209 in dollars and -$247 without the coins' moves (298 sides, t -0.6): Bitcoin's 4 hours +18 %, Solana's hour +9 %, Ether's -12 %, XRP's -9 %,
  34 to 66 windows each. The same rule in Bitcoin's 1-hour windows made +11 % there (90 windows, +$442 in dollars, +$624 hedged), which fits h10 and h11.
- New settings of `SlowBot`: `bet_kelly` (this part of the full Kelly stake for the gap, of all the bot owns, `usd` at most) and `top_up` (it buys more when the gap asks for at least so many dollars more than it holds). A market is bought on one side only.
- The bots that ran: shares at 30 to 50c lost (v9 -$1,610, v8w -$300, v16b and v16c -$767), the side that is ahead at 60c and more won (v36 +$312, v37 +$385, v9 +$349). v8w is up $552, but its first day made $1,017 of that; since 25 December it lost $722.
- Stopped: v9 (out of money), v16b and v16c (v12b and v14 have the same orders and hold on to more of what they win), v37 (v36 and v8l on one balance, both go on), v24 (v26 is the same from 2c on). Running: v4b, v5h, v8w, v8l, v12b, v14, v26, v36, v38.

### Taken twice (31 December)

A paper trade leaves the real order in the book. The fast bots' simulator remembers what each bot took (`race.Depletion`), the slow bots did so only for some buys. So a bot that sold 50 shares into a bid for five sold five again at every look: v26 on 29 December
30 times in 28 seconds. Sales at a price the bot had sold at within the last two minutes (fills of 22 to 31 December, `sells.py`, `deplete3.py`):

| bot | such sales | of all | dollars | gained against our own fair price | against the result |
| --- | --- | --- | --- | --- | --- |
| v26 | 1,178 | 2,484 | $3,725 of $18,484 | +$139 | +$315 (half of them have one) |
| v8w | 793 | 1,471 | $3,112 of $10,534 | +$49 | -$87 |
| v14 | 110 | 245 | $634 of $2,237 | +$24 | -$76 |

- So about half of v26's +$294 is not real, maybe all of it. The others sold at about what the shares were worth: little changes. Small sums also for k6 (+$13), q8 (+$24), t9 (+$28), t3 (+$21), t11 (+$50).
- Buying: v4b buys a market once and never sells, it is not affected. v26 put up to 14 % of its money into offers at a price it had paid there before; on the recorded books 3 % of what could be checked was really the same offer.
- One order has two names: who pays 36c for Yes offers No at 64c. 249 of v26's sales came with a buy of the other side at that very price.
- **Since then** (`taken.py`) every slow bot, also those for rewards, weather, Kalshi, tweets and experts, takes a real order once, whatever it is called, until others add to it. After a restart the offers of what it holds count as taken, until they change. Orders that
  would only get crumbs (under 5 shares) are not sent. Judge v26 and v8w by what they make from then on.

## Short windows: only for the fast

The calm rule (one $20 order a side, 4c, 15 to 95c, sold from 1c under the fair price on) in 5- and 15-minute windows on all trades of takers, dollars a day,
nothing taken out for the coin's direction; in brackets t. First our plain price, then with the usual gap taken out (`adjb.py`, `adjbtc2.py`):

| windows | days | price 1 s old | acting 2 s later | price 3 s old |
| --- | --- | --- | --- | --- |
| Ether 15m | 18 Nov - 14 Dec | +173 (8.9), +176 (15.5) | +36, +36 | +31, +24 |
| Ether 15m | since the new exchange, 8 days | +87 (2.4), +105 (4.8) | -1, +15 | -35, -3 |
| Solana 15m | 18 Nov - 14 Dec | +88 (6.7), +103 (11.9) | +13, +19 | +27, +31 |
| Solana 15m | since, 8 days | +40 (1.6), +52 (3.1) | -9, +12 | -29, -24 |
| XRP 15m | 18 Nov - 14 Dec | +71 (5.5), +69 (8.2) | +11, +16 | +10, +12 |
| XRP 15m | since, 8 days | +11 (0.5), +15 (1.0) | -12, +1 | -43, -40 |
| XRP 5m | 27 Nov - 14 Dec | +137 (6.8), +129 (8.3) | +36, +22 | -27, -29 |
| XRP 5m | since, 8 days | +251 (6.5), +255 (8.6) | +18, +78 | +35, +52 |
| Ether 5m | 17 - 21 Dec | +295 (3.9), +227 (5.7) | +103, +19 | -56, -17 |
| Solana 5m | 17 - 21 Dec | +93 (1.6), +97 (2.3) | -25, +74 | -85, +16 |
| Bitcoin 5m (fee 0.05) | 14 - 17 Dec | +536, +518 (6.6 and 9.0) | -39, -6 | -268, -208 |

A second decides everything: with the coin's price of the second before the trade the same rule earns 5 to 13 % a buy, with a price three seconds old it earns
nothing or, in Bitcoin, loses 5 %. Bots v18 and v18b (15m, plain price), v18c (15m, usual gap out) and v20 (5m, usual gap out; Ether, Solana, XRP) show what a bot
in Germany gets that looks four times a second: on their first day all of them lost ("The first day on paper").

Two warnings about numbers without the coin's direction in short windows. After such a buy the coin tends to move against us, by 1c within five seconds and 2 to 3c
within a minute on our own scale: the market already knows something our price does not (`revert.py`). A hedge booked at the coin's price of the trade earns that
move, a bot does not, so those numbers were about twice too high; in the slower markets there is no such drift (`drift.py`: within two standard errors of
nothing in every market). And part of what the market knows is the futures price: Binance's futures run ahead of its spot price, which follows 50 to 90 % of the
gap within 15 seconds (`futlead.py`). With it our price gets closer to the results in every test (t 3 to 7). On past trades the rule earns about the same with it
(`seqfut.py`), on every offer of the live books it helps ("The harder test"). Bots v18e (v18c with it) and v20c (v20 with it) try it out.

Here too it helps to take only gaps the coin has just opened (its last five seconds moved our price by 1c or more towards the buy, `short2.py`; since the new
exchange, usual gap out). 15-minute windows of all three coins: +$153 a day instead of +$165 with a quarter fewer buys and a smaller swing in each, two seconds late
+$43 instead of +$33. 5-minute windows: +$559 instead of +$629, late +$59 instead of +$94. Bots v18d (15m) and v20b (5m).

## Days ahead, and "will it hit $K"

Our price is worth less than the market's more than twelve hours before the end, and "will Bitcoin hit $K this week" markets were a dead end with it. But that
is about the level. What the market usually thinks of a strike is known from its own last hour, and our model only has to say how much the coin's last moves
should have changed it: take all of the usual gap of the last hour out of our price (`usual=1`, `usual_s=3600`), and the calm rule works there too. One $20
order a side, 2c, 10 to 95c, sold into any bid from 1c under the corrected price on; all trades of takers, 31 October to 20 December (51 days), Bitcoin and Ether,
plain dollars a day (t over events; `far1.py`, `far3.py`, `far4.py`):

| markets | first at every offer | always 2 s late | against the last trader |
| --- | --- | --- | --- |
| noon strikes, 3 to 72 hours before the end | +50 (6.7) | +20 (4.3) | +43 (5.0) |
| "hit" markets, any time | +58 (3.6) | +24 (2.3) | +66 (4.4) |
| both at $50 an order | +183 | +87 | +272 |
| both with a coin price three seconds old | +86 | +35 | +94 |

Half of the profit came in the two weeks from 14 to 27 November. From 5 to 20 December it was only $63 a day first at every offer and $11 always two seconds
late, for two reasons: fewer traders (takers in "hit" markets: $490,000 a day instead of $830,000) and bad luck with the direction. Without the direction a dollar
earned as much as before (first 4.0 % against 4.4 %, late 4.1 % against 3.7 %), so the edge itself is still there. On October's monthly "hit" markets, on which nothing was chosen, it earned +3.9 % of
the money first at every offer and +3.0 % late (30 days, `far7.py`), against +4.7 % and +4.3 % in November and December.

Positive in every week without the coin's direction, in both coins and for nearly every distance to the end (not in "between" markets 12 to 48 hours ahead when
late). A buy is sold after half an hour in the middle of the cases, so little money is bound and little depends on where Bitcoin goes. The bigger the gap, the more
a buy earns: first in line 2c 4 to 5 %, 4c 6 to 8 %, 7c 9 to 11 % of the money (two seconds late that is so in the "hit" markets only). Looking back four hours
instead of one buys more, holds twice as long and earns a little less per dollar. More than three days before noon there is little to get. Not proven: that offers a cent above the last bid really are there ("against the last trader") in books
as wide as these. The tape of the live bots will show it.

It pays to hold out for a cent more when selling here, because the books are two cents wide: sold only at 1c over the corrected price or more, both groups together
make +$118, +$56 and +$147 a day instead of +$107, +$44 and +$109, held an hour instead of half an hour. But the days get rougher: booked on the day of the sale
(`far8.py`), first at every offer 98 % of the days are up and the worst is -$20 when sold from 1c under on, 86 % and -$208 when sold 1c over. The daily Up/Down windows, 3 to 24 hours before
their end, pay the same way (28 windows of each coin: +4.3 % of the money without the coin's direction, t 4.8, `far1d.py`). Limit orders do not (`far5.py`: bids 3 to 7c under the
corrected price earn $2 to $6 a day). At $20 an order the rule binds $185 on average and less than $430 for 95 % of the time, at $50 $400 and $910 (`far6.py`).

**v27: a better measure of the usual gap.** In "hit" markets our price is far from the market's ("Bitcoin reaches $50,000 in December", at $45,371 with nine days to
go: ours 45c, the market's 28c, because the coin's recent swings were bigger than what the market expects). Such a gap is not the same number of cents at every price: when the coin
falls and our price goes from 45c to 30c, the market's goes from 28c to about 16c, not to 13c. So take the gap out on the normal curve (`usual_curve=1`: the gap is the difference of the two prices'
z-values), and look back four hours instead of one. All markets of the table and the daily windows, booked by day (`far9.py`), $20 an order:

| | first at every offer | always 2 s late | against the last trader |
| --- | --- | --- | --- |
| v23 (cents, one hour) | +113 a day, 98 % of days up, worst -20 | +45, 75 %, -32 | +111, 80 %, -96 |
| **v27 (curve in "hit" markets, four hours)** | **+159, 94 %, -18** | **+68, 75 %, -80** | **+150, 84 %, -74** |
| only the curve in "hit" markets, one hour | +123 | +53 | +120 |
| October's monthly "hit" markets, not used for choosing: v23 / v27 | +16 / +24 | +5 / +11 | +3 / +9 |

In noon strikes and in the last hours of the slower markets the curve is no better than cents. v27 binds $360 on average and less than $710 for 95 % of the time. Dead ends on the way: a limit on what all
open positions lose together when the coins move (`far10.py`: profit and swing shrink by the same share), and telling gaps the coin opened from gaps the market opened (`far11.py`: both
earn 3 to 7 % of the money).

Bots v24 (4c) and v26 (sells 1c over the fair price), until 26 December also v23 ($20), v23b ($50) and v27, in a process of their own (`polysim-far.service`, `data/far.env`, `data/paper-far`): two looks a second instead of four,
so that its hundreds of books never slow down the bots near the end. A bot with `usual_s` does not trade a market before it has watched it for six minutes, also
after a restart and when the price model changes twelve hours before the end.

## Running

`deploy/vps/polysim-slow.service`, bots in `data/slow.env` (example: `slow.env.example`), one look every 30 s,
at markets in their last three hours four times a second over a websocket (`slowfeed.py`; every 2 s
by asking when that is down), one telemetry file `data/paper-slow/telemetry.jsonl` that keeps positions over restarts. The dashboard reads it with
`--steady data/paper-slow`. `marks` rows (every 10 minutes: fair price, bid, ask of every market) and `open_value`
rows (exposure per coin) are there to judge the bots without the luck: subtract the exposure times the coin's move. `gap` rows
say how long and how many dollars were offered 3c or more under the fair price and what became of the offer (`after`: our
fair price, the bid and the ask 0.5, 1, 5, 30 and 300 seconds after it turned cheap), `later` rows what a bought share was worth
1, 5 and 30 seconds after the buy: a price of ours that was only late shows there at once. `books-<day>.jsonl.gz` in the same folder is a tape for
testing rules on every offer, not only on those a real taker wanted: every 5 seconds our fair price, the best bid and the
best offer of all markets in their last 3 hours, every 30 seconds of the others that are watched, and how far each coin's futures are ahead of its price. `wait_s` makes a bot wait until
an offer has been cheap for that long (v9s, v10s). `rest_buy` and `rest_sell` make a bot rest orders (v12, v13); `order_changes` in its
`open_value` rows counts the orders sent and cancelled.

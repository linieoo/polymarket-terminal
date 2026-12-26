# Post-count markets: Elon Musk on X, Donald Trump on Truth Social

`polysim-tweets` (`src/polysim/tweets.py`), bots `t…`, written on 23 December 2026 at linie's question whether the fair price idea works for
the Elon Musk markets and whether a tweet counter would help.

## The markets

"Elon Musk # of tweets December 24 - 26?": how many posts from noon to noon in New York, over two days (ten buckets of 25) or seven (30 buckets
of 20), or in a month (buckets of 40). About five a week, $0.6 to $3 million each. Trump's are weekly, about $0.1 million. Takers pay
`0.01 × p × (1 − p)`, makers nothing. Polymarket's own counter settles them (xtracker.polymarket.com): the posts it lists give the official
result in 267 of the 268 Musk markets since November 2025, and in 71 of 89 of Trump's (his counter lost posts for days in May).

## The fair price

Posts counted so far, plus a negative binomial number of posts in the time left:

- mean = his pace × the share of a usual day that is left × 1.03. The pace forgets half in six days (three to ten days are nearly as good,
  30 days are clearly worse), the share of each hour comes from the last 60 days.
- variance = mean + mean² × (0.168 / days left + 0.042) for Musk, 0.39 and 0.162 for Trump. Fitted on posts alone, never on prices. Musk's is the
  same in every month of the year. Trump's posts come in campaigns (190 on election day, 12 a day in December), so his far ends must be wide: with the first
  setting (0.071) four times as many weeks as expected ended beyond the 99 % mark. A second, wilder state in the distribution brings nothing for either (`tails.py`, `heavy.py`).
- What he did in the last minutes and hours says almost nothing more about the next hours. Tried and left out.

## What the past says

Every market since November 2025, prices every 3 hours (every 5 minutes since mid October), $20 a buy and 200 shares at most, one buy per side of
a bucket, from 36 hours before the count starts until an hour before its end, spreads as measured in the live books, fees included:

| Rule | Bot | Buys | Result | A week | t (by week) | Weeks up |
|---|---|---|---|---|---|---|
| 3c under our price, held | t1 | 2,300 | +20 % | +$137 | 4.9 | 70 % |
| half our price, half the market's, 2c | t2 | 1,666 | +21 % | +$106 | 4.3 | 70 % |
| t1, sold at 5c over our price | t3 | 2,300 | +27 % | +$180 | 5.0 | 70 % |
| only Yes, 1c and a quarter of the cost | t4 | 1,860 | +41 % | +$127 | 4.6 | 70 % |
| t1, up to four buys of $10, 12 h apart | t5 | 5,682 | +22 % | +$182 | 4.3 | 67 % |
| t1 on Trump's markets, twice the spreads | t6 | 748 | +21 % | +$54 | 2.3 | 48 % |
| t3 on Trump's markets, twice the spreads | t7 | 748 | +24 % | +$61 | 2.4 | 52 % |
| t2 on Trump's markets, twice the spreads | t8 | 637 | +32 % | +$68 | 3.0 | 50 % |

- t1 by fifths of the time: +$1,497, +$1,461, +$2,047, **-$439** (mid July to September), +$3,262. Worst week -$325.
- With three times the spreads still +15 % (t 3.3); without anything under 10c +12 % (t 4.0); only No +4 %, only Yes +44 %.
- Real takers in December paid what the test assumed (0.3c less on average, 86 buys compared).
- Trump's markets are the second opinion: the rule was fixed on Musk's before they were looked at (+15 %, +23 % and +25 % for t6 to t8 then; the numbers above are with the wider far ends).
- Our count alone is hardly better than the market's prices (as a forecast it is ahead by 0 to 0.05 a market). It earns because the market's
  mistakes are in the places where the two differ.

**The third test: six more accounts.** Until 24 November Polymarket also counted the posts of the White House, Khamenei, Ted Cruz, CZ, Zelenskyy and the mayor of New York: 326 more markets that the rule had never seen
(`others.py`, `six.py`; the spread of each account's number of posts fitted month by month on its own past, the market's spreads taken as twice Musk's). All three sets, with the counter as late as it really was (`allthree.py`):

| Rule | Bots | Musk, 264 markets | Trump, 70 markets | six others, 326 markets |
|---|---|---|---|---|
| 3c under our price, held | t1, t6 | +20 % (t 4.9) | +21 % (t 2.3) | +12 % (t 3.3) |
| that, sold at 5c over our price | t3, t7 | +24 % (t 5.0) | +24 % (t 2.4) | +24 % (t 4.8) |
| half our price, half the market's, 2c | t2, t8 | +19 % (t 4.2) | +32 % (t 3.0) | +14 % (t 3.2) |
| only Yes, 1c and a quarter of the cost | t4 | +38 % (t 4.5) | +41 % (t 2.1) | +20 % (t 2.5) |
| **either side, 1c and a quarter of the cost, sold at 5c over our price** | **t9, t10** | **+49 %** (t 5.7) | **+48 %** (t 2.9) | **+38 %** (t 4.6) |

- The last one is the best in all three. With spreads twice as dear it makes +46, +37 and +23 %, three times +36, +28 and +11 %; without its five best markets it keeps 78, 54 and 77 % of the gain; every quarter of the time was up in every set.
  It holds a share for three to four days and has about $200 at work for Musk's markets ($190 a week). t11 buys up to four times.
- Of the six accounts four were up with t1's rule (+7 to +39 %), New York's mayor was even and the White House down (-11 %).
- Selling early helps everywhere, whether at our price or 2 to 8c over it. The sales are real: in December those who really sold the same side within five minutes got 0.3c more than the test assumed (31 of 37 sales, `real2.py`).

**Patience matters.** With a look every five minutes instead of every two hours, +26 % became +13 %: right after a post the price has moved and our
count has not, so the bot buys what only looks cheap. Bought only what has been cheap for 30 minutes at every look: +28 % again. So `wait_min=30`,
and nothing within 20 minutes of a new post. Sales are the same: sold as soon as somebody pays 5c more, t3 makes +30 % and t9 +41 %; when he has
paid it for half an hour at every look, +37 and +59 % (`fine2.py`). So `wait_min` holds for both.

The program itself on the recorded week of 17 to 23 December (`replaybots.py`): t1 +$317 settled and -$190 on what is still open at the best bids. The
same rule without the patience lost $330 in that week.

**Orders that rest in the book instead** (`maker.py`, 17 to 23 December, every trade): no. Each of these events pays $100 a day in liquidity rewards, but in the weekly ones
the others' orders leave us a few cents of it, and where nobody else stands, in the last 24 hours, 50 shares a side lose $40 to $110 a day in every bucket. Whoever hits us
knows of a post that the counter has not shown yet: even orders that our own price backed by 3c lost 1.2 to 2.6c a share there, and 0.2 to 0.5c before the last day.

## Would a faster counter help?

- The official counter shows a post 36 to 305 seconds late (10 to 90 %), 170 s in the middle. On about ten days a year it hangs for hours.
- For these bots it hardly matters: since October +23 % with a counter that is five seconds late, +19 % with the official one, and the gap is
  the days when it hung. The bots do not trade while its last good reading (`lastSync`) is more than 15 minutes old.
- It would not win the race for fresh posts. In December (282,000 trades) a market's trades jump from 2 to 90 a minute in the first five seconds
  after a post. Takers earned 1.3 to 1.7c a share in the 2nd and 3rd second, nothing in the 4th and 5th, and lost 0.3 to 0.4c after that. All of them
  together made about $1,000 a day that way, and five wallets more than half of it.
- A direct counter would be the X API ($0.005 a post read), which needs a developer account of linie's. Not worth it so far.

## First results (26 December 2026)

Three markets are over: Musk 18-25 December ended at 380-399, Musk 24-26 December at about 100 posts (90-114), Trump 18-25 December at 80-99. After three days the
Musk bots are down $40 (t2) to about $270 (t11) of their $1,000, open bets at the middle of the book; the Trump bots are up $4 to $64.

- **Where it went.** Nearly all bets say that the count ends further from the market's favourite range than the market thinks. Both Musk markets ended in that range, Trump's
  next to it. In 13 months of Musk's markets the favourite of 36 hours before the end came in 38% of the time (its price said 43%); there t1 lost $25 a market and t9 $18, one
  range next to it they made $24 and $27, further off $66.
- **How bad is it?** Of the past three-day starts 4% were as bad for t1, and none of 364 for t9 (in percent of the money). The two results are one roll of the dice each, but this is
  no longer a normal start.
- **Not the prices.** The same days at the prices that the past tests assume give the same loss (-$150 against -$151 for t1, -$220 against -$207 for t9).
- **Not the pace either.** Musk posted 49 a day, we expected 53, the market about 49. With the market's own pace (read from its prices) t1 would have lost $114 instead of $151, and on
  all three past sets that pace gives the same profit rate as ours, so no new bot for it. What the bots live from is the spread of outcomes, not the middle.

## How to judge the bots

One week says little: t1's weeks scatter by about $210 around +$137. Two things are quicker than the profit: `marks` rows in
`data/paper-tweets/telemetry.jsonl` hold our price and the market's for every bucket every ten minutes (compare them as forecasts once the results
are in), and `cheap_min` / `offered_usd` in the fills show how long an offer had been there and how much of it.

Holidays are no trap for the bots that hold the high counts (t9, t11): against his pace of the weeks before, Musk posted 1.37 times as much at
Thanksgiving 2025, 1.31 times on 24 to 26 December 2025, 1.19 times at New Year and as much as usual at Thanksgiving 2026; only on 4 July it was
half (`study/holidays.py`).

Studies: branch `analysis-data`, `analysis/1223-elon/` (`history.py` and `tape.py` read the data, `study/` holds the tests).

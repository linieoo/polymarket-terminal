# Following the experts (e bots, `polysim-experts`)

Study of 27 December 2026. Scripts: analysis-data `analysis/1227-follow/`. Data: audit-data `follow1227/`.

**In short:** every trade on Polymarket is public, with the wallet behind it. In questions that take days (charts, films, economy, world news, politics, who says what) some wallets keep winning. Whoever buys the same thing up to a
day later, at most 3c dearer than they did, made about 10% on the money in the real trades from January to December, in nearly every kind of question and in 43 of 52 weeks. Following just anybody that way made 2%, so 6 to 8% is the honest number.

## Data

All 10,103 finished questions since January with $2,000 to $400,000 traded that are neither sport nor coin prices nor weather: 7.7 million takers' trades of 282,000 wallets.

## Who is an expert?

For every wallet and every question that was over **at that moment** (nothing from later is used) three results are kept:

1. what the wallet won or lost,
2. what it would have won with $20 on each side it bought,
3. what somebody would have won who bought the same five minutes to a day later, at most 3c dearer.

Each gives a t value (mean / deviation x square root of the number of questions), cut to -2 ... 4. The skill is the mean of the three. From 2 on, and from ten questions on, we call it an expert: 1,181 wallets in the year, 248 of them active in December.

## What following them pays

First offer to somebody else on that side from 30 seconds to 24 hours after the expert's buy, at most 3c dearer, no other expert on the other side, $20 at most and never more than others really bought, today's fees, held to the end:

| skill | questions | buys | on the money | t by question | weeks up |
|---|---|---|---|---|---|
| 1.25+ | 10+ | 15,481 | +8.4% | 11.0 | 49 of 52 |
| 1.75+ | 10+ | 11,849 | +9.8% | 10.3 | 46 of 52 |
| **2+** | **10+** | **10,080** | **+9.9%** | **9.6** | **43 of 52** |
| 2+ | 20+ | 9,246 | +10.5% | 9.5 | 42 of 52 |
| 2.5+ | 10+ | 6,944 | +9.8% | 7.9 | 40 of 52 |
| 3+ | 10+ | 3,381 | +8.8% | 4.7 | 37 of 51 |

- **Before and after 18 September** (the middle of the buys): +9.1% and +11.0%.

The next points come from earlier runs with nearly the same skill (kept by kind of question instead of over all, +11.6% on 6,560 buys):

- **The price they paid matters.** Their own buys make +16 to +20%, but their buy often takes the cheap offers away. Whoever then pays 6c more or worse makes nothing (-1%), 12c more: -9%.
- **Speed doesn't matter much:** the same from one second to an hour after them, still +10% from the second hour on. So do cheaper offers: whoever misses the first and takes the next one a minute later still makes +10.9%.
- **An expert on the other side** halves the result, two turn it into a loss.
- **Their sales** say nothing, large buys (over $200) say less than small ones.
- **By the price we pay** (held; behind it the same after just anybody): 10 to 20c +56% (-2%), 20 to 35c +31% (+5%), 35 to 50c +21% (+5%), 50 to 65c +10% (+5%), 65 to 80c +6% (+2%), over 80c +3% (+1%), under 10c nothing. A bot that
  only buys at 10 to 50c makes three times as much on the money (+33%), but with $1,000 not more dollars (+$21 a day at $20 a bet, worst fall $417), so there is none; e7 (up to 30c) watches that end.
- **By kind:** economy +12.6%, charts +22%, politics +22%, AI and app rankings +9.6%, TV +8.3%, world +6.9%, mentions +6.6%, tweets +6.4%, elections +4.1%, films -0.5%.
- **Not one lucky hit:** without the 20 best questions +8.7%, without the five best wallets +10.3%, without the 20 best +5.9%.

## What flatters this

Past trades only show offers that somebody wanted. The same rule on wallets of all kinds shows how much that is (no look at the other side here):

| skill | held | sold after a day | sold 10c up or after 2 days |
|---|---|---|---|
| over 2 | +8.6% | +5.8% | +8.3% |
| 1.25 to 2 | +5.3% | +3.3% | +5.4% |
| 0.5 to 1.25 | +4.8% | +2.3% | +4.9% |
| -0.25 to 0.5 | +2.7% | +1.7% | +4.1% |
| under -1 | +1.8% | +0.3% | +2.7% |
| just anybody | +1.7% | +0.4% | +3.1% |

So about 2 points are owed to the test when a buy is held or sold after a day, 3 when it is sold on a jump.

## Selling early

Half of what the experts know is in the price after a few hours, most after two days. Selling then makes less per bet but frees the money: with $1,000 that earns as much, in a calmer line.

## The bots

$1,000 of paper money each, live since 27 December 2026. "Past" is the bots' own code on the real trades from 1 February to 26 December, each trade of somebody else being an offer of its size. None of them buys when it costs over 10c less than the expert paid (see below):

| bot | rule | past, a day | worst fall | weeks up (48) |
|---|---|---|---|---|
| e1 | held to the end, questions that end within 30 days, $20 | +$22 | $395 | 42 |
| e2 | ... within 7 days | +$19 | $226 | 41 |
| e3 | sold after a day | +$22 | $145 | 42 |
| e4 | sold 10c up or after two days | +$27 | $156 | 44 |
| e5 | e4 with $50 | +$42 | $314 | 41 |
| e6 | skill from 1.25, 5+ questions, $10, within 14 days | +$17 | $160 | 45 |
| e7 | only up to 30c a share, $10, within 30 days | +$6 | $153 | 30 |
| e8 | e1 for economy, rankings, polls | +$7 | $383 | 33 |
| e9 | e1 for TV, charts, films, culture, mentions, tweets | +$14 | $162 | 37 |
| e10 | e1 for world, politics, elections | +$5 | $149 | 32 |
| e11 | e1 in the first hour only | +$18 | $262 | 41 |
| e12 | e4 in questions over $400,000 | +$9 (since November) | $209 | 7 of 9 |

**Not after a fall of more than 10c** (rule since the evening of 27 December). An open limit gets filled when bad news comes. On past trades such buys look best of all (+18% held, +32% sold on a jump), but they do so after just anybody, too (+9%, +17%):
past trades only show the cheap offers that somebody wanted, and who wants a share in the middle of bad news knows something. In the first five live hours e1 made five of them (Serbia's election night, Musk's tweet count, a box office) and lost $56 there, and nothing
on its other 19 buys. With the limit the rule makes +9.3% on past trades instead of +9.9%, just anybody +1.1% instead of +1.8%, so more of it is real.

**How it runs:** `polysim-experts-record.timer` adds the questions that ended to every wallet's record (`data/paper-experts/record.db`) every three hours. `polysim-experts` asks for Polymarket's list of all buys over $20 every 20 seconds
(one request), finds the experts among them, and watches the books of what they bought for a day. Their buys are kept in `signals.jsonl`, the best bid and offer of each every five minutes in `views-*.jsonl.gz`.
Before the first start, or after it stood still for more than two hours: `polysim-experts-record --out data/paper-experts --open` collects what the experts have bought so far in the open questions (about half an hour).

## Questions over $400,000

Tested on 27 December, after e12 had started: all buys of $20 and more since 1 November in 549 such questions (the Fed, the Senate, next prime ministers), experts by their record in the smaller ones, what isn't over yet counted at its last price.

| rule | after experts | after just anybody |
|---|---|---|
| sold 10c up or after two days (e12) | +3.0% (981 bets, 8 of 9 weeks up) | -1.7% |
| sold after a day | +2.5% | +0.9% |
| held, questions that end within 30 days | +8.0% (314 bets) | +5.1% |
| held, all | +5.9% | +5.6% |

The experts still help, but less than in smaller questions, and eight weeks are little. e12 stays as the only bot for them.

## Sport: no

The same study on games (1.28 million buys of $20 and more made before the start of 21,719 games since 1 November, 80,000 wallets; `analysis/1227-sport/` on analysis-data, data in audit-data `sport1227/`):

- The price is right: everybody's bets together make 0.0% before fees. The fee (5% x p x (1-p), 1.25c at 50c) costs 2.5% of the money.
- Winners exist: who won in the first four weeks made +2.6% before fees in the next four (t 3.3), wallets with 100 and more games +3.7% (t 3.8). The fee eats that: +0.2 to +1.3% is left for them.
- Whoever follows them 30 seconds later at most 1c dearer loses 2.5 to 3%, in every sport, for every length of record, hours before the start or minutes.
- Limit orders 1 to 4c under their price (no fee) lose 2 to 3% as well: they get filled when the price goes the other way.
- No kind of bet (spreads, totals, exact scores, favourites, long shots) is priced wrongly for everybody.

So there are no bots for sport.

## Three days on real books: the offers are gone (30 December)

The experts buy with orders that wait. Right after such a buy the next offer costs 7c more than they paid, the middle of the book 4.5c. Of 430 buys that the bots saw, only 108 could be followed within 3c, and from there on the
middle hardly moves (+0.2c after an hour, +0.3c after eight, +1.2c after a day). The year of past trades above couldn't show this: it holds only offers that somebody took.

The bots' 313 different buys since the fix of 27 December, valued at the middle: -5 %.

| buys | result |
| --- | --- |
| less than 4 hours after the expert, at most 3c cheaper than he paid, no tweet counts, nobody's words (126) | +1.7 % |
| all others | -13.1 % (t -3.1) |
| of these: 4 to 25 hours after the expert | -10 to -11 % |
| 3c and more under the expert's price | -13.5 % |
| tweet counts; "will he say ...?" | -20 %; -85 % (one evening) |

Orders of our own that wait at the expert's price would have made +2.7 %, but the same after just anybody's buy.

- Stopped: e1 to e6, e9, e10 and e11. **e13** is e1 with what is left: `window_h=4`, `fallen=0.03`, no tweets, no mentions. e7 (long shots), e8 (money and tech) and e12 (large questions) go on as they are.
- If e13 is under zero after 150 finished bets, the idea is finished.

**31 December: the record stood still for a while.** `polysim-experts-record` asked for the finished questions page by page with `offset`, which Gamma refuses from 2,100 on (error 422). At the end of the year more than 2,000 events with the tag "finance" were closed
in three days, so the job broke off there and left out every tag after it. It now follows the cursor of `/events/keyset`.

## How to judge

The buys of the first look (27 December, 18:28 UTC, 19 sides at once and one of them by mistake) don't count.

They all follow the same wallets, so they win and lose together. After about 300 finished bets (two weeks): +4 to +8% on the money is what the past suggests; under zero means that others have closed the gap or that the offers are gone by the time we
see them. `views-*.jsonl.gz` tells which: compare the price an hour and a day after each signal with the offer at the signal.

## Before real money

Some experts may know things that aren't public. We only see their public trades, but whether following them is fine with real money has to be checked first, like our own eligibility and the place the orders come from. The offers are small: $17 a bet on average at $20, $36 at $50, $62 at $100.

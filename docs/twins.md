# Small questions that Kalshi asks too: rain, gas price, film scores, ship traffic

`polysim-twins` (`src/polysim/twins.py`, bots `q…`), written on 27 December 2026 after the weather bots had shown that Kalshi's prices run ahead of Polymarket's (docs/temps.md).
The question here: is that so in other markets, too? Study: analysis-data `analysis/1227-lead/`, prices and trades: audit-data `leads1227/`.

**In short:** in large markets the two exchanges move together within seconds, there is nothing for us. But some small questions that both repeat every day or week are traded on Kalshi far more than on Polymarket, and there
its price is simply the better one. Whoever sold or bought against it on Polymarket lost, in four kinds of questions, in old and new days alike. Eight paper bots trade that since 27 December, nine since the 28th, and all but one wait a minute before they buy (below: "The minute in which it begins to rain").

## What was looked at

Everything both exchanges trade was listed on 27 December and the same questions were paired. Past prices of Kalshi (minute by minute) and all real trades on Polymarket (105,000) back to August were laid side by side.

| Kind | Looked at | Result |
|---|---|---|
| Sports | 978 games | the same price within seconds: a pure race, nothing for us |
| Netflix and music charts | 121 weeks | Kalshi is not better, nothing |
| **Rain in a dozen US cities, daily** | 122 days since 20 August | **holds** |
| **Average US gas price, daily** | 69 days since 17 October | **holds** |
| **Rotten Tomatoes score of new films** | 47 films since August | **holds** |
| **Ships through five straits, weekly, and the busiest day in Hormuz** | 29 questions since 16 November | **holds** in the week itself, nothing before it begins |
| Rain and snow of a whole month | 8 months | looks good, but Seattle is read from another station (SeaTac there, "Seattle City Area" here: over 6 inches against 5 to 5.75 in November), New York alone is one question a month: left out |
| Trump's approval, best AI model, Fear & Greed | | names, dates or ranges don't fit, or no past prices: not tested |

## The rule

Kalshi's price a minute old is the chance. A share of Yes or No is bought when it costs 4c less than that, fee included, and has done so for more than a minute (`wait_min`, since 28 December), and held to the end. For numbers (gas, scores, ships) Kalshi asks "above 3.355?", "above 3.360?" …; the chance of
one of Polymarket's ranges is the difference of two such prices. Often the two are one step apart ("80+" here, "above 80" there: exactly 80 is the difference); then the chance is read off a normal curve through the thresholds beside it.
That reading fits what happened better than taking the neighbour's price as it is (films: log score 0.478 against 0.509), the dollars are the same. What lies further from Kalshi's thresholds is left alone: 24 such bets lost $84.
Only while Kalshi's own bids and offers leave no more than 10c of room.

The bots' own settings on the past's real trades, bought at first sight (somebody took each of these offers; at most $20 on one side of one market and never more than was traded; account of $1,000):

| | days | bets | money | profit | a day | bets won | win / loss | questions up / down | weeks up / down |
|---|---|---|---|---|---|---|---|---|---|
| q1 rain | 128 | 613 | $7,813 | +$2,376 (+30 %) | +$18.6 | 63 % | +$12 / −$9 | 82 / 25, t 5.9 | 18 / 1 |
| q2 gas | 71 | 153 | $2,234 | +$1,083 (+48 %) | +$15.3 | 78 % | +$12 / −$9 | 47 / 10, t 4.5 | 10 / 1 |
| q3 films | 150 | 395 | $6,571 | +$3,355 (+51 %) | +$22.4 | 58 % | +$25 / −$14 | 41 / 5, t 6.2 | 21 / 0 |
| q4 ships, from Tuesday of the week on | 35 | 173 | $2,665 | +$809 (+30 %) | +$23.0 | 58 % | +$17 / −$12 | 22 / 7, t 4.0 | 5 / 0 |
| q5 all, from 2c, $100 a question | 155 | 1,334 | $18,429 | +$5,141 (+28 %) | +$33.2 | 63 % | +$12 / −$11 | 186 / 72, t 6.9 | 21 / 1 |
| q6 all, from 4c, $50 | 154 | 1,168 | $28,910 | +$8,546 (+30 %) | +$55.5 | 63 % | +$22 / −$18 | 182 / 57, t 6.9 | 21 / 1 |
| q7 all, from 2c under Kalshi's own bid | 155 | 1,245 | $16,989 | +$5,411 (+32 %) | +$35.0 | 63 % | +$13 / −$11 | 190 / 59, t 7.7 | 21 / 1 |

q8 sells as soon as somebody pays the fair price; past trades can't tell whether that would have worked.

In films the No side earned most (+85 % on its money, t 3.2; Yes +23 %, t 1.5): Polymarket expects better scores than Kalshi, wrongly. The ships' result rests on five weeks only, and five straits in the same week are not five
independent questions: the weakest of the four.

**These numbers flatter.** Every one of these offers was taken by somebody, and we would have to be there before them:

- Kalshi's price may be old: five or fifteen minutes make no difference (rain +$20.4 and +$21.0 a day instead of +$20.3). It is not a race for news.
- But the offer has to be there. Without the first cheap trade of a side, from 20 seconds after it on, these parts of the profit are left: rain 37 %, gas 52 %, films 72 %, ships 86 %. The first five wallets already take 54 to 65 % of
  the cheap offers in rain, gas and ships, 22 % in films.
- Without the best tenth of the days rain still earns +$8.9 a day, films without theirs +$56 each.

So half of the table would be a good result. The paper bots see only offers that are there when they look (every ten seconds), buy each of them once, and are filled a second later on a newly fetched book: that is the real test.

## The minute in which it begins to rain

After two days all q bots were down, and rain had lost 10 of 11 bets. The recorded prices show why, three times out of three (New York time):

| Bought at first sight | Kalshi's price as the bot knew it | ... read again a minute later |
|---|---|---|
| Tampa, 27 December 16:40:42: No at 51c | No 65c | No 7c: it rained |
| San Francisco, 28 December 00:28:48: No at 77c | No 88c | No 10c: it rained |
| Los Angeles, 28 December 10:29:56: Yes at 80c and 78c | Yes 83c | Yes 72c: a new forecast |

Whoever sits in Polymarket's book reacts to the news within seconds, the bots read Kalshi once a minute. What looks cheap in that minute is the lost side, and nobody else wants it. The test could not show that: it knew only offers that somebody had taken, and in
1,439 such trades Kalshi's price moved over 20c against the buyer within the minute only four times. (The e bots fell into the same trap on their first evening, see docs/experts.md.)

So a side must now have been cheap at every look for 75 seconds, by then Kalshi's price has been read again. On the past's real trades that keeps the return on the money and costs bets (`patient.py`; offers that nobody took meanwhile are missing there, so the number
of bets is a lower limit):

| | bets | money | profit | a day | bets won | t by question |
|---|---|---|---|---|---|---|
| q1 rain | 217 | $2,863 | +$600 (+21 %) | +$4.7 | 62 % | 2.2 |
| q2 gas | 50 | $860 | +$527 (+61 %) | +$7.8 | 88 % | 3.1 |
| q3 films | 288 | $4,748 | +$2,392 (+50 %) | +$15.8 | 60 % | 4.5 |
| q4 ships | 105 | $1,657 | +$454 (+27 %) | +$12.9 | 61 % | 2.3 |
| q5's settings (q9) | 823 | $12,010 | +$2,930 (+24 %) | +$18.8 | 63 % | 4.4 |
| q6 | 633 | $17,756 | +$5,853 (+33 %) | +$37.5 | 64 % | 4.1 |
| q7 | 684 | $10,211 | +$3,302 (+32 %) | +$21.2 | 66 % | 5.0 |
| q8's buys | 637 | $9,318 | +$3,132 (+34 %) | +$20.1 | 63 % | 4.8 |

In the first 29 recorded hours a wait of 70 seconds would have cost 2 of 22 cheap offers in films, 3 of 17 in ships and 4 of 9 in gas, and what was still there was worth no less five minutes later. q5 goes on buying at first sight, q9 is its twin
with patience. **Buys of q1 to q4 and q6 to q8 before the restart on 28 December don't count when they are judged.**

## Resting orders: no

Our own bids X cents under what Kalshi's price says a share is worth, both sides, no fee, filled when a real taker's trade went through our price (`maker3.py`, $20 a side): rain loses at every distance (−6 to −22 %, t down to −4.5), films
make nothing (−4 to +6 %), gas and ships look good in some settings only (gas +12 to +53 %, ships −5 to +28 %, t 1 to 2, the newer half near zero). Who pays far more than Kalshi's price usually knows something Kalshi doesn't show yet.

## Do both settle alike?

- **Rain:** both read the National Weather Service's daily climate report of the same stations. 26 of 1,588 results differed, 21 of them in Houston and Chicago until the end of October; since November
  four of 584 (Miami on 15 to 17 December: Yes there, No here; Houston on 21 December the other way round). A share is counted as worth 1 % less.
- **Gas:** both take AAA's figure; one of 70 days differed (18 December). Also 1 %.
- **Films:** both take the Tomatometer on Monday at 10 in New York. "By Any Means" was read a week apart: events whose ends don't fit together are left out.
- **Ships:** both take IMF PortWatch, 29 of 29 agree. Results come up to a week after the end, the money is tied up until then.

## Service

`polysim-twins --out data/paper-twins --every 10`, settings in `data/twins.env` (example: `deploy/vps/twins.env.example`), log `data/twins.log`. Kalshi's public prices need no account and are read once a minute, nine requests.
`telemetry.jsonl` holds fills, misses, results and the bots' values; `views-YYYYMMDD.jsonl.gz` holds, minute by minute, what Kalshi says about every range and Polymarket's best bid and offer, for later tests.
The hourly line in the log names the questions that have no price on Kalshi: rain of the day after tomorrow and films two weeks ahead are normal there, a question of today is not.

## How to judge

About 10 January. Expect some 5 to 10 bets a day over all kinds. q1 to q4 are four separate ideas; q5 to q9 trade the same questions with other rules and win and lose with them. q9 against q5: what a minute's patience is worth.
Good: +10 to +20 % on the money and the bids a few minutes after the buys not lower than the price paid. Under zero after 150 bets of a kind: others were faster, or closed the gap.

## Ideas for later

Polymarket's own feed instead of a look every ten seconds, if the paper bots miss too much · months of more cities · snow on New Year's Eve · before real money: both exchanges' rules on using their data, and whether linie may trade at all.

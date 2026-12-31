# Bots that live on liquidity rewards

`polysim-rewards` (`src/polysim/rewards.py`), bots `r…`, written on 22 December 2026. The idea needs no speed: Polymarket pays makers for orders that rest near the middle of a
book, and in small markets hardly anybody collects it. On 22 December, 17:58 UTC, 7,780 markets paid $71,547 a day.

## Do people really earn it?

Yes. Of 700 wallets that trade in such markets 441 were paid more than $5 in the 14 days to 22 December, together $720,000, about $51,000 a day (public activity rows of type `REWARD`; `rewardwho.py`).
What is left after their trading, from the exchange's own account figures:

| Wallets whose rewards are at least 1 % of what they traded | Number | In profit | Median kept of the rewards |
|---|---|---|---|
| more than $5,000 of rewards in 14 days | 29 | 90 % | 25 % |
| $1,000 to $5,000 | 45 | 84 % | 27 % |
| $200 to $1,000 | 64 | 53 % | 6 % |
| $50 to $200 | 24 | 29 % | −38 % |

Since they joined these wallets were paid $7.0 million in rewards and lost $4.4 million in trading. So the rewards are real, the takers take most of them back, and care decides. The largest farmer
of our markets was paid $974,000 since November 2024 and keeps $512,000.

### How they do it

`farmers.py` read all trades of 75 of these wallets (14 days, 178,952 trades), `farmersjudge.py` what each fill was worth later. Together they were paid $25,700 a day and lost $17,000 of it.

- A share they are filled on is worth 1.9c less than they paid ten minutes later, 1.6c after six hours, 1.3c today. It brings about 2c of rewards. That is the whole business: the margin is a quarter.
- What it costs depends on the market. Near 50c a share loses 2.2c, near 5c or 95c 0.4 to 0.8c. Politics, sport and technology cost most, tweets, war, coins and stock markets least. A hit after a quiet hour is worse than
  one among many. Takers of more than 100 shares take 2.2c, those of 10 shares or less lose to the maker.
- The small ones that do well sell a fill again within 2 to 30 seconds, as takers, 1.2 to 2.1c lower. That is no cheaper than holding, but the money is free for orders in other markets: one wallet is paid $258 a day and holds $33 of
  shares. Others hold for days and need far more money.
- How far from the middle? On our own tape (463 takers) the score an order gets, divided by its chance to be hit, is about the same between 10% and 50% of `v`, best at 20 to 40%, and half of that at 70%.
- Yes or No makes no difference.
- With how much money? Cash and shares together, the best small ones are paid 11 to 18 % of it a day. With $5,000 to $20,000 it is 2 % a day, above that half a percent. Most wallets with less than $2,000 lose, as they trade more than they
  are paid.
- `pastfarm.py` and `pastfarmsim.py` put our 25 shares into the past week of 1,200 paying markets: a share filled lost 1.1 to 1.6c, like theirs. Orders at 10 to 20 % of `v` did best. Markets with less than $500 of trading a day paid about
  as much as busy ones and were hardly ever hit. The profit itself is too good to be true there: a price that jumps over our order without a trade is not seen, and today's thin books don't stay thin.

### One balance

The docs say that open orders bind the money: an order may be as large as the balance less what other open orders need. In practice one balance stands behind the orders of every market at once. The proof is in the payments
(`rewardcensus.py`: everybody who was paid in the last nights, from the chain): eleven New York weather markets of October and November were never settled and still pay $654 a day. Ten wallets that hardly trade share that pool. Their orders
need $1.08 million if each is paid for on its own; the ten hold $137,000. The largest has $39,096 and is paid what orders of $39,041 in each of the eleven markets bring. So $1,000 can quote in hundreds of markets, and small wallets do:
one with $1,256 trades in 875 markets and is paid $426 a night. What is filled does take money away everywhere, so holdings must not pile up. (`bind=1` gives the rule of the docs.)

### How large, where, how often to move

The past week again, with 1,122 markets and the hardest case added: whenever the price jumps over our order, somebody takes all of it, but only if he is still right six hours later.

- 25 shares a side win even then (paid $1.03 a market and day, lose $0.61), 100 shares only where `v` is 6.5c (paid $2.37, lose $1.86), 500 shares lose (paid $4.92, lose $12.57), except perhaps in the best quiet markets. Without the hardest
  case all of them win. A larger order earns more, but not in proportion; what it can lose grows in proportion.
- Sport, coins and stocks cost the most. They have `v` of 4.5c or less, so `v_min` leaves them out.
- What pays best now pays 60 % of it half an hour later and half after 45 minutes: others find it too. Always moving to the best 36, every five to ten minutes, brings 20 to 65 % more than staying (`payfade.py`, our tape).

### What the first hours on paper taught

From 2:15 to 4:42 PM New York time on 22 December the twelve bots were paid at $4,100 a day and lost $8,000 a day on 434 fills. `fillprices.py` fetched the price minute by minute around each of them.

- More than half of the loss came from eleven brand-new markets of two events: "Will Jensen Huang say Blackwell during his CES 2027 keynote?", "Will Trump say Cuba during his Christmas Eve calls?". A pool of $100 a day each and nobody
  else there, so all bots went in, and whoever had read up took 20 to 40 cents from all of them at once: 17c a share. Without these markets the twelve together were about even (−$196 a day), r1 to r5 at +$59 to +$156.
  Such markets are left out now (`words`).
- The real makers in the same markets and hours lost 1.3 to 1.6c a share (200 trades of our tape; 5 to 6c in the markets on words). Ours lost 5c outside the markets on words, half of it to orders of others that jump over
  ours without a trade. A maker who watches the book all the time moves along with them, one who looks once a minute stands in the way. r13 to r15 look every 15 seconds; `rewardtape.py --every 15` records what is needed to test it.
- In the last four days before the end the losses are higher, on our tape and in the past week alike, so `end_h` is 96 now.
- A market that has moved far since yesterday goes on moving. In the past week (1,034 markets, 110,000 hours), hardest case, 25 shares lost $0.58 a day where the price was within half a cent of the day before, $0.9 at 2 to 3c, $1.4 at
  5 to 8c, $2.5 at 12 to 20c and $3.9 above that, and the pay was the same. Leaving out what moved more than 12c (`day_max`; the exchange's list has it as `one_day_price_change`) cuts the loss by 40 % and the time in the book by 13 %.
  Net a market and day where it pays $1 or more: from −$0.02 to +$0.56 in the hardest case, from +$1.54 to +$1.78 when all jumps count. 25 shares at 20 % and 100 shares at 40 % show the same. The jump rule looks back 30 minutes instead of 15 now.
- **The first day of a market is the dangerous one** (`age_h` = 24 since the evening of 22 December, 7:15 PM). In the two hours after the rules above came in, orders in markets under a day old lost $225 on 1,981 shares, all others $34 on 4,161
  (the pay of all bots in the same two hours: $254). "Will The Hunger Games gross at least $5M on its 6th weekend?", six hours old and never traded before, fell from 60c to 29c within a minute and hit eleven bots. The past week says the same (`agelevel.py`, 25 shares at 20 %
  of `v`, dollars a day in the book, 150 to 280 markets a line):

  | Age of the market | pay | loss, all jumps | loss, hardest case |
  |---|---|---|---|
  | first 3 hours | 2.92 | 53.14 | 83.09 |
  | 3 to 6 hours | 2.99 | 6.23 | 21.10 |
  | 6 to 12 hours | 3.29 | 3.14 | 11.39 |
  | 12 to 24 hours | 2.99 | 1.37 | 7.67 |
  | 1 to 3 days | 2.81 | 0.33 | 3.79 |
  | 3 to 7 days | 2.14 | 0.59 | 3.27 |
  | 7 to 30 days | 1.34 | −0.17 | 2.49 |
  | older | 1.29 | 0.13 | 2.30 |

  The second and third day pay best. The markets on what somebody will say were 1 to 4 hours old when they cost us so much, so part of that was their age.
- Where the less likely side costs 10 to 30c a fill hurts less than near 50c: in the past week's hardest case ($1.8 to $2.5 a day against $3.0 to $3.3), in the trades of 75 farmers (2.2c a share near 50c, 0.4 to 0.8c near 5 to 10c) and in our own
  fills in markets a day old or more. r16 and r17 test it. (Counted per dollar of pay it is no advantage once a market is a day old: leaving out 30c to 50c takes away a quarter of the pay and a tenth of the loss.)
- **What a market costs does not depend on what it pays**, so a small promise is not worth the risk. Past week, markets older than a day, 25 shares at 30 % of `v`, dollars a day in the book (`sizes.py`):

  | The market promises our orders | markets | pay | loss, all jumps | loss, hardest case |
  |---|---|---|---|---|
  | $1 to $2 a day | 125 | 1.46 | 0.06 | 3.31 (±0.47) |
  | $2 to $4 | 55 | 2.82 | −0.21 | 4.10 (±0.60) |
  | $4 to $8 | 33 | 5.37 | 0.70 | 4.76 (±1.39) |
  | $8 to $16 | 8 | 13.09 | 4.05 | 7.10 (±2.96) |
  | more | 7 | 25.19 | 2.12 | 6.01 (±3.13) |

  The first two hours of the live bots look alike: a market cost them roughly $2 to $4 a day whether it promised 30 cents or $6 (young markets included, large errors). Suppose only half of the promise is really paid, as others find our good markets too, and the truth lies halfway between the two cases: then all markets
  from $1 a day on lose $101 a day together, those from $5 on earn $91 (30 markets). With 50 shares the best limit is $8 to $10. Rule of thumb: about 20 cents a day for each share we offer on a side, which leaves 20 to 40 markets for $1,000.
- Larger orders earn more only as long as nobody means them: in the hardest case the 36 best markets give 25 shares at 20 % of `v` +$255 a day, 50 shares +$221, 100 shares +$86 and 200 shares −$388.
- That a market has just become thin is no bad sign in itself (706 hours of tape): what counts is how much it pays. Where 25 shares get $2 a day or more, the pay on the tape is several times the loss.

### The first night with all rules (23 December, 00:20 to 11:25 UTC)

15 of the 17 bots ended the night higher, open shares counted at the middle. Dollars a day on $1,000 (`rewardmids.py`):

| | r1 | r2 | r3 | r4 | r5 | r6 | r7 | r8 | r9 | r10 | r11 | r12 | r13 | r14 | r15 | r16 | r17 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| paid | 132 | 209 | 141 | 64 | 106 | 160 | 179 | 84 | 96 | 334 | 171 | 115 | 132 | 200 | 164 | 165 | 105 |
| trading | −76 | −18 | −21 | +34 | −96 | −66 | −168 | −21 | −44 | −441 | −149 | −232 | −19 | −8 | −91 | −23 | −23 |
| net | 56 | 192 | 120 | 97 | 11 | 94 | 11 | 63 | 53 | −108 | 22 | −117 | 113 | 192 | 73 | 142 | 81 |

- One market ("Shipping targeted in Hormuz on December 19?") gave ten of them $180 together by luck. Without its best event each of the bots with small orders in few markets still made $42 to $161 a day.
- About half of what the books promise is really paid (r1 49 %, r2 58 %, r14 56 %, r9 85 %): others come to our markets between two looks at all markets.
- A filled share was worth 2.8c less half an hour later (±0.3, 41,150 shares, 190 events). Worst are orders of others that jump over ours (−3.9c), then trades beyond our price (−2.0c); trades that had to eat the others at our price first cost nothing.
- What a market costs a day again did not depend on its promise: $1.3 where it promised under $2, $2.8 at $2 to $3, $1.2 at $3 to $5, $4.1 at $5 to $8, a gain above that.
- **Shares pile up.** Most bots lost $20 to $50 of cash an hour to what they hold, r16 was down to $30 after five hours and could no longer place full orders. The same 13.6 hours on the 15-second tape, r14's rule ($50, 20 %, 18 markets), dollars a day:

  | What happens to a fill | pay | trading | net | net if all is sold to the best bids at the end | cash at the end |
  |---|---|---|---|---|---|
  | kept, offered at 20 % of `v` | 229 | −86 | 143 | 58 | 165 |
  | the oldest sold to the best bids while cash is under $300 | 233 | −109 | 124 | 53 | 347 |
  | that, at most 50 shares a market, offered at 10 % of `v` | 223 | −92 | 132 | 57 | 300 |
  | sold to the best bids after 30 minutes | 226 | −213 | 13 | −14 | 753 |
  | sold to the best bids at once | 224 | −234 | −10 | −26 | 861 |

  So selling at once, as r7 did, eats the reward, and selling the oldest only when cash gets short costs next to nothing. All r bots do that now (`reserve` = 300).
- Size, distance and smallest promise on the same tape, with that rule and up to 40 markets: 25 shares at 20 % of `v` from $5 a day on net 148 (91 if sold), at 30 % 121 (82), at 40 % 89 (62); 50 shares at 20 % from $10 on 100 (34), from $5 on 122 (45); 100 shares from $20 on 25 to 76 (−49 to 8);
  25 shares in up to 150 markets from $1 on 79 (−2). It agrees with the past week above. That is **r18**.
- The hour of the day hardly matters (past week, 25 shares, 147 markets that promise $2 or more, `hours.py`): in every two hours of the day a market costs $0 to $1.1 a day by trades alone and $3.1 to $4.8 in the hardest case. On the weekend the hardest case is about a third lower.
- Looking every 15 seconds instead of once a minute: +$2 to +$18 a day for five rules, 7 % together. Useful, not decisive.
- Selling at once (r7) and large orders (r10, r12) did worst. They were wound down on the morning of 23 December for less than half an hour (`markets` = 0, about 6:44 AM New York time) and then went on: one night is too little to drop them, and they cost the server next to nothing.

### Are the rewards worth what paper says? (23 to 25 December)

linie asked: "why reward bots look so good. do you take into account that somebody can just buy shares?" Yes, a trade with us is in the numbers, but not every one. Scripts: `analysis-data`, `analysis/1225-judge`.

- **60 hours, 10,121 fills:** 16 of 18 bots are up, $19 to $144 a day on $1,000 (r14 144, r18 124, r13 119, r6 117, r3 113; r12 −71, r10 −85). Since their start all 18 have lost money on trading; the rewards pay for it: 7 times over at r13, 3 times at r14,
  not at all at r10 and r12. A filled share is worth 3.1c less after half an hour (± 0.3). What decides is how much is paid per filled share: 7.6c at r13, 6.5c at r18, 1.8c at r10, 1.4c at r12.
- **Buyers whom paper cannot see** come only because our order is the best one, which it is 35 to 77 % of the time, by 1 to 2c. In 40 hours of recorded books and trades (an own level for every market and side, `elastic.py`) 11 to 25 % more takers came for each cent
  that the best offer was better, and the middle then moved 1 to 2c their way within half an hour. Added to the bots (`attract.py`) that is 20 to 80 % more fills. Even if each of these buyers knows 3c, it costs r1, r3, r5 and r13 less than $3 a day, r6, r8, r14 and r17 about
  $20 and r18 $29. With three times as many of them: r13 −9, r1 −10, r8 −59, r6 −80, r18 −117. Orders further out and small orders care least.
- **26 hours on which no rule was chosen** (recorded 23 December 11:30 to 24 December 13:59 UTC, replayed), net a day: r6 126, r1 116, r13 114, r5 107, r18 102, r3 98, r17 90, r8 88 … r9 −5, r16 −31, r12 −39, r10 −133.
- **Do the others leave us less when we come?** After 38,636 newcomers with a pair of orders the score of all others was between 4 % lower and 11 % higher half an hour later than in as good a market without a newcomer (`react.py`). So hardly.
- **Real wallets** that get as much reward per dollar traded as r1, r5, r6, r8, r13, r14 and r18 (8c or more; 22 of the wallets above): 20 of 22 are up, but they keep about 45 % of the rewards. Our bots show 72 to 95 %. **So half of what paper shows, about $50 to $80 a day on $1,000, is a sober guess.**
- **A sturdier rule.** 20 settings on both tapes (`grid.py`), judged by what is left if the loss on every fill were twice as large. Best: r13's orders (25 shares, 40 % of `v`) only where less than $2,000 a day is traded. Net 131 and 124 a day, with doubled losses 107 and 101. At 50 % of `v`
  it is 119 and 108, doubled 113 and 94. At 20 to 30 % of `v`, or with more markets that pay less, doubled losses leave −38 to 52. Larger orders are worse again (50 shares: 60, doubled −97).
  With only $300 (24 markets, 50 % of `v`): 119 and 87, doubled 106 and 72. These are **r19** and **r20**. r10 and r12 have lost in every test but one and only sell what they still hold.

### A sideways morning, and the day in the question (25 December)

From 8 AM to 1:30 PM in New York most of the bots went sideways: $20 to $80 of rewards each, and about as much lost on filled orders. Since 1 AM the fills of all bots together had cost $736, measured at the newest middle.

- **One surprise hits all bots, because they quote the same markets.** "Shipping targeted in Hormuz on December 26, 2026?" fell from 83c to 41c within minutes at 11:57 AM: 13 bots, −$166. "Emily in Paris" as the top show of the week on Netflix went from 50c to 2c between
  3 AM and noon: 11 bots, −$112. For one bot alone that is $10 to $15 each.
- The first of the two should have been out of bounds: the bots stay away from the last four days of a market, but that market is listed until 31 December and only its question says that it is about tomorrow. Since 23 December 161 fills (7 events) were of this kind, less than four days before the
  day in the question. After half an hour they had lost 10.3c a share (± 4.0), all others 2.7c (± 0.3). These markets paid 2 % of all rewards.
- **So the day named in the question now counts as the end if it comes before the listing's end** (`known_by`). On 26 hours of recorded books every rule earns the same with and without it (within $7 a day), so it costs nothing and keeps such surprises out. It is no proof of more profit: thanks to one
  lucky ship market (+$274) these fills are even up $66 in total.

## The rules of the exchange

[docs.polymarket.com/programs/liquidity-rewards](https://docs.polymarket.com/programs/liquidity-rewards):

- A market has a pool (dollars a day), a largest distance `v` from the middle and a smallest order that counts. The middle lies between the best orders that are big enough to count.
- Once a minute every order scores ((v − distance) / v)² × its shares. Bids for Yes and offers of No are one side, the rest the other; the smaller side counts. One side alone counts a third,
  and nothing where the middle is below 10c or above 90c.
- The pool of the day is shared by score and paid at midnight UTC. Less than a dollar a day is not paid.
- The list of markets has the exchange's own figure `market_competitiveness`: the sum of all makers' scores divided by the pool. Our count from the book agrees with it (240 markets on 22 December: correlation 0.95, median
  ratio 1.06), so the pay on paper follows the same formula.
- All terms: `GET https://clob.polymarket.com/rewards/markets/multi` (500 a page, the newest markets come last, so read every page).

## What the bot does

Once a minute (`look_s`) it looks at the books of its markets, and every ten minutes at all markets. It takes the ones where its small quote would get the most: at least a dollar a day, the middle
between 10c and 90c, somebody else's bid and offer near enough to the middle to count (without them the middle says nothing about the price; the first start of 22 December, without this rule, went straight
into empty books that promised $1,767 a day), little trading (in busy markets others know more), at least a day old, at least four days to the end (or to the day that the question names), at most two markets of an event, no weather (that belongs to the other agent), nothing on what somebody will say. There it keeps a bid and an offer at the same distance
from the middle. It holds at most `most` × `usd` shares of a side, stays away for an hour after the middle has moved 4c within half an hour, leaves a market that has moved more than 12c since yesterday, and takes its orders back 12 hours before the end.

## How strict the paper version is

- Pay: from the real book of each minute with our orders added. The others' score is the mean of their two sides, which is at least what they really score.
- A real trade beyond our price fills us before anybody else. A trade at our price serves first what lay there before us. A real order that reaches our price trades with us.
- Open shares count at the bid, what somebody pays for them now. Until 31 December 2026 they counted at the middle of the book, so every r bot's curve has a step down there, and not a small one: r13 $151 of its $1,148 in open shares, r19 $126 of $860, r11 $98 of $914, r20 $71 of $310.
  These markets are thin, the bid is often far below the middle. A bot that waits for the result or sells with a resting order gets more than that, so the truth lies between the two; the lower number is the safer one to judge by.
- What it cannot see: takers who would have come only because of our better price. They may know something. So real fills will be more, and worse: how much is measured in "Are the rewards worth what paper says?".

## The bots

All start with $1,000 on 22 December 2026, r6 to r9 half an hour after the others, r10 to r12 at 2:20 PM New York time, r13 to r15 at 4:52 PM, r16 and r17 at about 7:15 PM, r18 on 23 December at about 7 AM. The rules `words`, `end_h` = 96 (4:55 PM), `day_max` (about 5:05 PM) and `age_h` = 24 (about 7:15 PM) came in for all of them, `reserve` = 300 with `sell_min` = 0 (23 December, about 7 AM: the oldest holding is sold to the best bids while cash is under $300) for all that didn't have it.

| Bot | A side | Markets | Distance from the middle | Only |
|---|---|---|---|---|
| r1 | $25 | 36 | 40 % of `v` | |
| r2 | $50 | 18 | 20 % | |
| r3 | $50 | 18 | 40 % | |
| r4 | $50 | 18 | 70 % | |
| r5 | $50 | 18 | 40 % | two weeks or more to the end, less than $5,000 a day traded |
| r6 | $25 | 36 | 20 % | less than $500 a day traded |
| r7 | $25 | 36 | 20 % | sells a fill at once to the best bids, as a taker with the market's fee |
| r8 | $25 | 36 | 20 % | one side costs 3c to 15c |
| r9 | $25 | 36 | 20 % | never better than the price where 50 shares of others lie before it |
| r10 | $100 | 150 | 40 % | `v` of 5.5c or more (no sport, coins, stocks), at least $2 a day; the order that brings a holding down lies at 10 % of `v`; sells the oldest to the best bids while cash is under $300 |
| r11 | $25 | 150 | 30 % | the same from $1 a day on |
| r12 | $500 | 150 | 40 % | the same from $4 a day on, two weeks or more to the end, sells while cash is under $600 |
| r13, r14, r15 | | | | r1, r2 and r11 again, but they look every 15 seconds |
| r16 | $50 | 75 | 20 % | r14 where the less likely side costs 10c to 30c |
| r17 | $25 | 150 | 30 % | r15 where the less likely side costs 10c to 30c |
| r18 | $25 | 40 | 20 % | at least $5 a day, looks every 15 seconds, at most $25 a market, brings a holding down at 10 % of `v`: everything learned so far |
| r19 | $25 | 36 | 40 % | r13 where less than $2,000 a day is traded |
| r20 | $25 | 24 | 50 % | the same on a balance of $300, sells while cash is under $100: a rehearsal for a small test with real money |
| r21 | $25 | 80 | 50 % | r20's rule on the full $1,000, sells while cash is under $300 |

r19 and r20 started on 25 December, r21 on 30 December. Stopped on 30 December: r10 and r12 (they had placed nothing new since 25 December), r2, r7, r9 and r16.

### Four days later: distance pays (30 December)

Since 26 December the rewards have halved (r13: $119 to $135 a day before, $66 to $79 now), while a filled order costs as much as before. So the graphs are flatter, and the bots whose orders lie close to the middle lose:

| orders at | results since 26 December |
| --- | --- |
| 40 to 50 % of `v` | r1 +$128, r3 +$139, r13 +$116, r19 +$100, r20 +$92 (with $300), r5 -$6 |
| 70 % | r4 +$40 |
| 30 % | r11 +$88, r15 +$113, r17 +$73 |
| 20 % | r2 -$42, r6 +$4, r7 -$82, r8 +$9, r9 -$28, r14 +$27, r16 -$156; only r18 (at least $5 a day) +$97 |

`data/paper-rewards/middles.jsonl` has every change of the middle in their markets, up to six hours after the last fill there, so each fill can be judged later.

`rewardreplay.py` (branch `analysis-data`, `analysis/1222-slowmarkets`) runs the same bots on the tape of `rewardtape.py`: 240 and more reward markets, every minute, with all trades.

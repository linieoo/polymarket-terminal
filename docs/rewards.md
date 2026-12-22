# Bots that live on liquidity rewards

`polysim-rewards` (`src/polysim/rewards.py`), bots `r…`, written on 22 December 2026. The idea needs no speed: Polymarket pays makers for orders that rest near the middle of a
book, and in small markets hardly anybody collects it. On 22 December, 17:36 UTC, 6,012 markets paid $53,892 a day.

## The rules of the exchange

[docs.polymarket.com/programs/liquidity-rewards](https://docs.polymarket.com/programs/liquidity-rewards):

- A market has a pool (dollars a day), a largest distance `v` from the middle and a smallest order that counts. The middle lies between the best orders that are big enough to count.
- Once a minute every order scores ((v − distance) / v)² × its shares. Bids for Yes and offers of No are one side, the rest the other; the smaller side counts. One side alone counts a third,
  and nothing where the middle is below 10c or above 90c.
- The pool of the day is shared by score and paid at midnight UTC. Less than a dollar a day is not paid.
- All terms: `GET https://clob.polymarket.com/rewards/markets/multi` (500 a page, the newest markets come last, so read every page).

## What the bot does

Once a minute it looks at the books of its markets, and every half hour at all markets. It takes the ones where its small quote would get the most: at least a dollar a day, the middle
between 10c and 90c, little trading (in busy markets others know more), at least 36 hours to the end, at most two markets of an event. There it keeps a bid and an offer at the same distance
from the middle. It holds at most `most` × `usd` shares of a side, stays away for an hour after the middle has jumped 4c, and takes its orders back 12 hours before the end.

## How strict the paper version is

- Pay: from the real book of each minute with our orders added. The others' score is the mean of their two sides, which is at least what they really score.
- A real trade beyond our price fills us before anybody else. A trade at our price serves first what lay there before us. A real order that reaches our price trades with us.
- What it cannot see: takers who would have come only because of our better price. They may know something. So real fills will be more, and worse.

`rewardreplay.py` (branch `analysis-data`, `analysis/1222-slowmarkets`) runs the same bots on the tape of `rewardtape.py`: 240 and more reward markets, every minute, with all trades.

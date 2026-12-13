# Race model: was the bot in time for the shares?

A paper order never reaches the real exchange, so the simulator has to decide
what would have happened if it had. The hard part is competition: other
traders and other bots act in the same milliseconds. This document is how the
simulator decides, and what it records so that every decision can be checked.

## Clocks

Everything is in **exchange time**, in milliseconds, taken from the feed's
`timestamp`. Each order carries its own timeline:

| Field | Meaning |
| - | - |
| `seen_ts` | exchange time of the newest book event the bot had when it decided |
| `send_ts` | exchange time the order left the bot (local clock + measured offset) |
| `arrival_ts` | `send_ts` + one order leg (sampled from measured latency) |
| `match_ts` | `arrival_ts` + taker delay (150 ms; 100 ms from 18 Dec 15:00 UTC) + engine time |

A resting (maker) order takes its queue place at `arrival_ts`. A cancel takes
effect at `cancel_sent_ts` + one order leg.

## Deferred resolution

Nothing is decided when the bot acts. An order is resolved only after the
feed has moved `resolve_guard_ms` (default 250 ms) past its `match_ts`, so
every competitor trade and cancel that came before it is already known. Paper
acks therefore arrive later than live acks; that is the price of knowing.

## Takers

At `match_ts` the order walks a time-indexed copy of the real book: the book
as it stood at that exact millisecond, not when the bot looked.

- Anything stamped at the same millisecond as the match happened first. Ties
  go against the bot.
- Liquidity that an earlier paper order took is hidden from later paper
  orders (*depletion*). When the real level later drops, later real traders
  are assumed to have taken what was left first; when it grows, the new
  orders are really there.
- The two outcome books of a market are one book (NEX mirrors every Up level
  onto Down at 1 − p with the same `seq`). A bot buying Up at 0.52 and a bot
  selling Down at 0.48 compete for the same shares.
- Paper maker orders of other bots sit in the queue at their estimated place
  and can be filled by a paper taker. Reaching the bot's own resting order
  cancels the rest of the taker order (self-trade rule).
- A marketable `post_only` order is rejected at arrival. A FOK/FAK that is not
  marketable at arrival is killed at once, as on the real exchange. A held
  order cannot be cancelled.

## Trades arrive before the book shows them

Measured on 13 Dec (pre-NEX feed): the full book that follows a trade is
stamped about 110 ms after the trade print (p95 about 1 s). So the print,
not the book, marks when shares were taken. On a print the simulator takes
the size off the level at the print's timestamp (side from the print: a BUY
taker takes the asks), on that token and on the mirrored level of the other
token. The later book then shows no further change. Trades printed only on
one token (measured: almost all of them) still move both books; a trade
printed on both tokens within 5 ms with the same size counts once.

## Makers

A paper order rests behind everything displayed at its price when it starts
resting. From then on, in exchange-time order:

- Trade prints at its price eat the queue ahead first; what goes past fills it.
  The print size is used, not the drop in displayed size.
- Cancels at its price are split between ahead and behind by `queue_model`:
  `pessimistic` (default, cancels come from behind first), `proportional` or
  `optimistic`. The queue ahead can never exceed the displayed size.
- New orders at its price join behind it.
- A trade at a worse price means a taker went through its level: it fills.
- A new real order on the other side at a crossing price would have matched
  it: it fills (cause `crossed`). Trades against that crossing order are not
  counted again.
- Paper orders at the same level keep time priority among bots: volume one
  bot's order absorbs does not reach the bots queued behind it.
- Changes up to and including the millisecond the cancel lands still hit the
  order (it can be picked off while the cancel is in flight).

## The race report

Every marketable order gets a `race` record (JSONL telemetry):

| Field | What it tells you |
| - | - |
| `outcome` | `WON`, `PARTIAL`, `LOST`, `IMPROVED` (got more than it saw) or `NOTHING_SEEN` |
| `seen_available_u`, `match_available_u`, `filled_u` | shares within the limit when the bot looked, when it matched, and what it got |
| `lost_to_trades_u`, `lost_to_cancels_u`, `lost_to_bots_u`, `added_u` | where the difference went between seen and match |
| `competitor_trades[]` | each trade in the window with `ms_before_match` |
| `required_lead_ms` | how many ms earlier the match had to be to get `min(wanted, seen)` |
| `fill_curve` | fillable size had it matched at −500 … +500 ms |
| `slack_ms` | how much later it could have matched and still got the same fill |
| `order_leg_ms`, `taker_delay_ms`, `decision_ms`, `feed_delay_ms` | where the time went |

Makers get `queue_ahead_before_u`, `ms_resting` and the fill cause on every
fill, and `filled_before_cancel_u` when a cancel was too slow.

## Known limits

- The real book is a feed, not the matching engine. Queue position is an
  estimate; `queue_model` sets how cautious it is.
- A paper taker cannot move real orders, so a real trader acting after it is
  assumed to take what the bot left (depletion), not to be blocked.
- Real takes ahead of a paper maker by another paper taker do not move the
  maker forward (cautious).
- Weighted volume for rebate tiers is cumulative, not a rolling 30 days.
- Re-measure on the NEX feed (from 14 Dec): trades on one or both tokens,
  book-after-trade delay, and how far behind the watermark late events
  arrive (`polysim-feed-report`), which sets `resolve_guard_ms`.
- Exchange-clock offset and order-leg latency must be calibrated from the
  bot's own host before results are trusted.

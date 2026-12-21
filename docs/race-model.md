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

Nothing is decided when the bot acts. An order is resolved only after its
own market's feed has moved `resolve_guard_ms` (default 250 ms) past its
`match_ts`, so every competitor trade and cancel that came before it is
already known. Each market has its own clock: across markets the NEX feed
arrives up to 7 s apart, within a market it arrives in order. The one
exception is the subscribe snapshot, which comes from a fresh cache while
the incremental stream can run ~0.8 s behind during slow-reader bursts; the
snapshot does not move the market's clock, and the deltas that follow it are
inserted before it by timestamp (sizes are absolute, so history stays right).
A quiet market resolves once the whole feed is `quiet_market_guard_ms` (5 s)
past.

In a replay, bots run on a virtual clock and the exchange is fed ahead of
them, so answers arrive exactly at decision time plus the leg back. Running
paper live on the real feed, answers come once the guard has passed, later
than live answers; that is the price of knowing.

## NEX order rules (docs: nex/trading-reference, checked 14 Dec 2026)

- Every order gets one answer (`order_reply`), as POST /order would give it:
  rejections are HTTP 400 with the CLOB wording; accepted orders are
  `live` or `matched`; an order canceled at placement is a 200 with status
  `canceled`.
- FOK that cannot fill in full on arrival, and FAK with nothing to match,
  are rejected at once. Held FOK that cannot fill in full at release, and
  held FAK that find nothing, are canceled.
- An incoming order that trades and leaves less than the minimum size has
  that remainder canceled (status matched). A resting remainder under 0.01
  shares is canceled.
- Reaching your own resting order cancels the rest of the incoming order.
- Held orders cannot be canceled. A GTD that expires while held, or a market
  cleared while the order is held, is rejected with the NEX reason. A cancel
  that overtakes its order fails ("order not found") and the order lives.
- Resting orders are removed (status invalid) when the market resolves.
- All fills of one taker match share one trade id (settlement group).
- Taker delay 150 ms, 100 ms from the 18 Dec 15:00 UTC maintenance window.
- Assumed, not documented: a partly filled order whose rest goes on the
  book answers `live`; the open-order limit is unknown (off by default).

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
- A new real order on the other side at a crossing price rests only because the
  paper order is not really there. Next to it, it would be marketable: the
  exchange holds it for the taker delay (or refuses it, if post-only), and the
  paper order can still be cancelled in that time. So it fills the paper order
  (cause `crossed`) one taker delay after it appeared, if the paper order is
  still there. The rest of a taker order printed at the same millisecond has
  waited already and fills it at once. Trades against that crossing order are
  not counted again. (Until 21 Dec every crossing order filled at once, which
  made maker bots look worse than they are: those fills were all of m1's loss.)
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
- NEX feed measured 14 Dec (two hours, Mac via VPN): trades print on one
  token (0.3% on both); the after-trade book has the trade's timestamp and
  arrives with it; feed lag p50 60-80 ms, p95 0.5-0.6 s; ~550 seq gaps an
  hour in bursts (messages missing mid-stream), so books between a gap and
  the next full book are uncertain.
- Exchange-clock offset and order-leg latency must be calibrated from the
  bot's own host before results are trusted.

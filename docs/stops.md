# When nobody can trade on Polymarket

The exchange stands still now and then, for work on it or because something broke. Its books stay where they were, the
world moves on, and every offer in them looks like a bargain. On paper the bots bought such bargains until 1 January 2027.
Nobody can: the exchange refuses every order. This page says what such a stop looks like, what the bots do in it
(`polysim.guard`), what the paper exchange does, and what is left for the program that one day sends real orders.

## What happened so far

| When (UTC) | How long nobody traded | What was said |
| - | - | - |
| 16 December 2026 15:17:01, 17 December 15:14:33, 18 December 15:13:54, 19 December 11:19:26, 21 December 15:06:22 | 2 min 44 s to 2 min 52 s each | planned work (17 to 21 December), 11 to 38 minutes announced; once only 9 minutes before |
| 1 January 2027, 04:28:25 to 04:43:01 (31 December, 11:28 to 11:43 PM in New York) | 14 min 36 s | "We are having issue with Polygon" five minutes before trading stopped |

The short ones are all alike: 44 to 52 seconds of standstill while the exchange restarts, one trade, then two minutes in which it
[takes resting orders only](https://docs.polymarket.com/trading/matching-engine), so that nobody can trade.

The last one in detail: orders refused ("cancel-only") from 04:28:25 on, hardly any message until 04:37:45, then books that
move at half their usual rate while still nobody trades, then trading. So neither "messages come" nor "the books move" shows
that the exchange is open. Trades do: in the Bitcoin 5-minute windows somebody trades nearly every second, day and night. In
91 recorded hours without a stop there were 1,725 pauses of 3 seconds, 226 of 5, 13 of 9, and only 8 of 15 or more. A bot
that stops after 15 seconds without a trade waits 0.02% of the time for nothing.

## What the bots do

`Guard.why` names the state; "" means all is well.

| State | When | What the bots do |
| - | - | - |
| `exchange_stopped` | no trade in any Bitcoin window for 15 s | nothing; orders in the book are taken back |
| `exchange_starting` | for 30 s after the first trade that follows | the same: the first books are thin and wild |
| `exchange_late` | the newest message is over 3 s old, or 3 s ahead of our own clock | the same: what we see is the past, or our clock is wrong |
| `exchange_refuses` | an order was refused for a reason that is not the order's (HTTP 425, 429, 5xx), got no answer, or took over 3 s: for 30 s, or as long as the exchange asks; not logged in or not allowed from here (401, 403): until somebody looks | the same |
| `exchange_unknown` | our own connection was lost and no trade has been heard since, or the recorder is silent for 30 s | the same |
| `exchange_announced` | from 10 minutes before an announced stop until it is over | buy nothing, take resting orders back, still sell what their rule sells |
| `exchange_outage` | the status page reports a major outage, or one that speaks of trading being off | the same |
| `price_stale` (fast bots only) | every source of the coin's price has gone quiet | nothing, orders are taken back |

- The **fast bots** (`polysim-paper`) hear the trades themselves (`runner.PaperVenue.guard`, `StrategyBot._evaluate`).
- **All others** read `data/exchange.json`, which the recorder (`polysim-record --exchange`) writes every two seconds:
  `{"ts", "why", "since", "traded", "notices", "stops"}`. A program of its own can do the same with two lines:
  `guard = GuardFile("data/exchange.json")` and, before it buys, `if guard.why(): ...`.
- **Announcements** come from [status.polymarket.com](https://status.polymarket.com), asked once a minute through the
  interface its own page uses. Work on the perpetuals is left out. Without an answer the last one counts on.
- What a slow bot remembers of cheap offers ("cheap for three minutes") starts anew after a stop: that an offer
  stood there while nobody could take it proves nothing.
- The dashboard shows the state at the top, every stop as an amber stripe in the graphs, and the last ones in a tooltip.

Tested on the recording of 1 January with a bot that wants to buy every 5 seconds: 123 buys inside the stop without all
this, one refused order with it, and the first buy 30 s after the reopening. Before and after the stop it bought
109 and 111 times instead of 116 and 117.

## What the paper exchange does

With `SimSettings.halt_ms` (on in `polysim-paper` and `polysim-replay`) an order that arrives while nobody trades for 15 s is
refused with HTTP 503 "Trading is currently cancel-only", as the
[real one](https://docs.polymarket.com/trading/matching-engine) does, and nothing crosses an order of ours in the book. Live
it takes a moment to know whether a pause is a stop, so an order that arrives more than 5 s after the last trade waits for
the answer. `--no-halts` and `--no-guard` turn the two off in a replay.

## Taking back what could not have happened

What a bot wrote stays as it is. New rows put its money and shares right, and the dashboard marks them:

- `{"type": "correction", "bot_id", "usd", "why", "undoes"}`: dollars, with the reason shown in the graph;
- a `fill` with `"source": "void"`: the opposite of a trade whose market is still open, at the same price.

`python -m polysim.undo TELEMETRY FROM_MS TO_MS WHY` shows the rows, `--write` adds them. Only while the service is stopped:
it reads them when it starts (all services know both kinds, `--carry` too). Used once, for the trades of 1 January 2027: about
$305 of profit on ten bots that nobody could have made, and the open positions of eight. The short stops of December are left as they are: 37 trades,
together -$93, in curves of runs that started with fresh money anyway.

## What a program that sends real orders must do on top

The bots' side is ready and runs since 1 January 2027, 11:05 UTC: `strategy.base` tells a refused order from one without an answer (`api.not_placed`), never
sends a second buy into a window whose first got no answer, takes a trade back that the chain refused (`FAILED`), and
every refusal that is not the order's fault stops all bots for 30 s. Nothing in this repo sends real orders. Whoever
builds that, after linie's go, still needs:

1. Write every order down before it is sent, with its own id. No answer, a lost connection or an HTTP 5xx means "unknown":
   look the order up by that id. The same signed order can be sent again (the exchange takes it once), a newly signed one can't.
2. After every reconnect compare trades, open orders and the balance with the exchange's: trades of the gap are not sent again.
3. Limits that no bot can change: dollars an order, dollars a market, loss a day, and a file that stops everything when it exists.
4. Immediate orders with a price limit only (FAK or FOK). For resting orders the
   [heartbeat](https://docs.polymarket.com/trading/manage-orders), which cancels them when we fall silent; it is not guaranteed.
5. After a restart of the exchange only post-only orders count for two minutes (HTTP 503 `post_only_mode`): `exchange_refuses` covers it.

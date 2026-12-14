# polymarket-terminal

A paper-trading terminal for Polymarket. Many bots, each with its own demo
balance, trade against the real order book with Polymarket's real rules:
tick and minimum size, taker delay, fees, maker and taker rebates. The first
markets are BTC Up/Down 5m and 15m; markets are registered with their own
rules so more can be added.

The core question it answers for every paper order: **was the bot in time for
the shares?** See [docs/race-model.md](docs/race-model.md).

Rules last checked against docs.polymarket.com on 14 Dec 2026 (NEX)
(`polysim.config.RULES_VERSION`).

## Layout

| Module | Role |
| - | - |
| `book.py` | time-indexed L2 book; every level change split into trade, cancel and add parts |
| `race.py` | taker matching against the book at match time, depletion, race reports |
| `maker.py` | queue position and fills for resting paper orders, cancel races, priority between bots |
| `mirror.py` | Up and Down books as one pool |
| `engine.py` | the exchange: order checks, latency, taker delay, deferred resolution, settlement |
| `ledger.py`, `fees.py` | per-bot balances, reservations, fees, rebate tiers |
| `feed.py` | market-channel message parser, archive reader, sequence cursor |
| `recorder.py` | records the raw live feed for BTC 5m/15m (`polysim-record`), gzipped hourly files |
| `feedreport.py` | measures a recording: feed lag, sequencing, trades on both tokens, book-after-trade delay (`polysim-feed-report`) |
| `api.py` | what bots code against: the order methods of the official SDK (`place_limit_order`, `place_market_order`, `cancel_order`, ...), on paper |
| `runner.py` | async bots on a virtual clock over recordings (`replay_bots`); answers at decision time plus the leg back; user-channel fills |
| `replaycli.py` | `polysim-replay`: replay recorded hours with bots, print a summary, write telemetry |
| `livepaper.py` | `polysim-paper`: the same bots on the live feed and the real clock, fills simulated |
| `prices.py` | `polysim-record-prices`: public BTC/USD trades from Coinbase and Binance (no account), merged into replays as `PriceTick` |
| `bots/examples.py` | two probe bots (a taker and a maker) that exercise everything |
| `replay.py` | older synchronous replay helper (tests) |
| `latency.py`, `telemetry.py` | latency model, JSONL telemetry sinks |

## Use

```bash
pip install -e '.[dev]'
pytest
polysim-record --out data/raw --series 5m,15m   # run on the bot host; stop: pkill -TERM -f polysim-record
polysim-feed-report data/raw/market-20261213-11.jsonl.gz
```

A bot is plain async code; the same code runs on paper and live:

```python
class MyBot:
    async def on_market_event(self, ctx, ev):
        book = ctx.book(ev.asset)            # the bot's own view of the book
        resp = await ctx.client.place_limit_order(token_id=ev.asset, price="0.45", size="10", side="BUY")
        if resp.ok: ...                      # AcceptedOrder; rejections raise RequestRejectedError

    async def on_user_event(self, ctx, msg): ...   # fills and order updates
```

```bash
polysim-replay data/raw/market-20261214-12.jsonl.gz --bot mybots:MyBot --feed-delay-ms 20 --out data/replays/run.jsonl
```

Lower level:

```python
from decimal import Decimal
from polysim import SimExchange, make_order

ex = SimExchange()
ex.register_market(condition_id, (up_token, down_token))
ex.account("bot-a").deposit(Decimal("1000"))
for ev in feed_events:            # live feed or polysim.feed.read_archive(...)
    ex.on_feed(ev)
    ...                           # bots call ex.submit(make_order(...)) / ex.cancel(...)
```

## Not built yet

- The live client wrapper around the SDK (a manual switch, off), for a server
  in a region where Polymarket allows trading.
- The resolution price itself (Chainlink BTC/USD 60 s TWAP via Polymarket's
  PolyBolt stream) needs CLOB API credentials and a Chainlink API key.
- Latency calibration from the bot host; strategy bots.

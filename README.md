# polymarket-terminal

A paper-trading terminal for Polymarket. Many bots, each with its own demo
balance, trade against the real order book with Polymarket's real rules:
tick and minimum size, taker delay, fees, maker and taker rebates. The first
markets are BTC Up/Down 5m and 15m; markets are registered with their own
rules so more can be added.

The core question it answers for every paper order: **was the bot in time for
the shares?** See [docs/race-model.md](docs/race-model.md).

Rules last checked against docs.polymarket.com on 13 Dec 2026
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
| `replay.py` | runs recordings through the simulator with bots attached |
| `latency.py`, `telemetry.py` | latency model, JSONL telemetry sinks |

## Use

```bash
pip install -e '.[dev]'
pytest
polysim-record --out data/raw --series 5m,15m   # run on the bot host; stop: pkill -TERM -f polysim-record
polysim-feed-report data/raw/market-20261213-11.jsonl.gz
```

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

- CLOB-compatible REST/WS gateway, so bots can switch to live by changing the URL.
- Latency calibration from the bot host, strategy bots.
- Pruning old book history during long replays (it is kept in memory).
- Live mode stays a manual switch and is off.

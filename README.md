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
| `taken.py` | the same memory for the slow bots: what one of them took from a real book stays taken |
| `maker.py` | queue position and fills for resting paper orders, cancel races, priority between bots |
| `mirror.py` | Up and Down books as one pool |
| `engine.py` | the exchange: order checks, latency, taker delay, deferred resolution, settlement |
| `guard.py` | can anybody trade right now? Stops, announcements, late messages and refused orders, for all bots ([docs/stops.md](docs/stops.md)) |
| `undo.py` | takes paper trades back that could not have happened, without touching what was written |
| `ledger.py`, `fees.py` | per-bot balances, reservations, fees, rebate tiers |
| `feed.py` | market-channel message parser, archive reader, sequence cursor |
| `recorder.py` | records the raw live feed for BTC 5m/15m (`polysim-record`), gzipped hourly files |
| `feedreport.py` | measures a recording: feed lag, sequencing, trades on both tokens, book-after-trade delay (`polysim-feed-report`) |
| `api.py` | what bots code against: the order methods of the official SDK (`place_limit_order`, `place_market_order`, `cancel_order`, ...), on paper |
| `runner.py` | async bots on a virtual clock over recordings (`replay_bots`); answers at decision time plus the leg back; user-channel fills |
| `pull.py` | `polysim-pull`: copy finished hours from the recording server, checksum, mark copied |
| `replaycli.py` | `polysim-replay`: replay recorded hours with bots, print a summary, write telemetry |
| `livepaper.py` | `polysim-paper`: the same bots on the live feed and the real clock, fills simulated |
| `prices.py` | `polysim-record-prices`: public BTC/USD trades from Coinbase and Binance (no account), merged into replays as `PriceTick`; polls Gamma for each window's official price to beat and final price (`WindowInfo`) |
| `official.py` | `polysim-official`: the official start/end prices of past windows from Gamma, for hours recorded before the poll |
| `chainlink.py` | Chainlink BTC/USD (spot and the 60 s TWAP the markets settle on) through Gravia's data API: live source `gravia` of the price recorder, `polysim-chainlink-history` for past days; key in `GRAVIA_API_KEY` or `~/.polysim.env`, never in the repo |
| `twapcheck.py` | `polysim-twap-check`: which price source tracks the official start/final prices best |
| `strategy/fair.py` | the TWAP fair-value model: reference tape, volatility, learned gap to Chainlink, P(Up) |
| `strategy/base.py` | strategy bot base: windows, positions, order helpers, telemetry tables (features, decisions, order links, calibration, window results) |
| `strategy/bots.py` | first strategy bots: A1 `TwapTaker`, B1 `FairMaker` (with B5 close-out), C3 `ChainArb` |
| `strategy/report.py` | `polysim-report`: P&L split, mark-outs, forecast quality vs the market, execution, risk, price-to-beat calibration |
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

Strategy bots (see [docs/strategies.md](docs/strategies.md)) need the price
files and the official window prices next to the market files:

```bash
polysim-official --from 2026-12-14T08 --to 2026-12-14T15 --out data/official
polysim-chainlink-history --from 2026-12-14T08 --to 2026-12-14T18 --out data/chainlink   # needs the Gravia key
polysim-replay data/raw/market-20261214-15.jsonl.gz \
    --prices data/prices/prices-20261214-1[45].jsonl.gz data/official/official-20261214.jsonl.gz \
        data/chainlink/chainlink-20261214.jsonl.gz \
    --bot polysim.strategy.bots:TwapTaker=a1 --bot polysim.strategy.bots:FairMaker=b1 \
    --bot polysim.strategy.bots:ChainArb=c3 --param a1.edge_min=0.04 --feed-delay-ms 20 --out data/replays/run.jsonl
polysim-report data/replays/run.jsonl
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

## Recording server

The recorders run on a small Linux server (systemd units in `deploy/vps/`);
a computer at home pulls each finished hour and keeps it.

```bash
# from a machine with the repo and an ssh key the server accepts
git archive HEAD | ssh vps 'mkdir -p polymarket-terminal && tar -x -C polymarket-terminal'
ssh vps 'bash polymarket-terminal/deploy/vps/install.sh'
ssh vps 'sudo systemctl enable --now polysim-record polysim-prices polysim-prune.timer'
# the Gravia key goes in ~/.polysim.env on the server (GRAVIA_API_KEY=..., mode 600), never in the repo

# on the computer that keeps the data (Linux, macOS or Windows with OpenSSH)
polysim-pull --host vps --every 600
```

Live paper trading on the server: `data/paper.env` holds the bots
(`PAPER_ARGS=--isolated --bot ...`), then `systemctl enable --now
polysim-paper`. It takes reference prices from the price recorder over local
UDP (`--relay` / `--price-relay`, so Gravia's one connection is shared) and
writes `data/paper/<run>/telemetry.jsonl` for `polysim-report`.

`polysim-pull` copies files untouched for 3 minutes, checks their SHA-256
and then writes `<file>.copied` on the server; the server's hourly prune
deletes only marked files older than a day (or oldest first below 15 GB
free). The market feed is about 5 GB an hour on the wire (the server does not
compress it) and 0.55 GB an hour stored.

## Not built yet

- The live client wrapper around the SDK (a manual switch, off), for a server
  in a region where Polymarket allows trading.
- Polymarket's own price stream (PolyBolt) needs CLOB API credentials; the
  Chainlink price comes through Gravia instead (third-party, beta, one
  stream per key), with Coinbase/Binance as fallbacks.
- Latency calibration from the bot host; strategy bots beyond A1, B1, C3.

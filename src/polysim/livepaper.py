"""Paper trading on the live feed: bots on the real clock, fills simulated.

    polysim-paper --bot polysim.bots.examples:ProbeTaker --bot mybots:MyBot=b2 --out data/paper

Connects to the market channel like the recorder (same discovery of the BTC
5m/15m windows), feeds every event to the paper exchange and to the bots as
it arrives, and answers orders at decision time plus the network leg back.
Nothing is sent to Polymarket except the market-channel subscription.

The exchange only decides an order once its market's feed is past the match
time (``--guard-ms``, 50 ms by default: a market's sequenced stream arrives in
order), so on the live feed answers come about one feed delay later than they
would live; first test, 14 Dec with the 250 ms guard: median ~0.5 s. The
exchange resolves at most every ``--process-ms`` (10 ms), not after every
frame. Replays of the recording (``--record``) give the exact timing.

Telemetry goes to ``<out>/<run>/telemetry.jsonl``; a status line per bot is
logged every minute. Stop with Ctrl-C or ``pkill -TERM -f polysim-paper``.
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import json
import logging
import time
from decimal import Decimal
from pathlib import Path

from .api import PaperClient
from .config import SimSettings
from .engine import SimExchange
from .events import PriceTick, WindowInfo
from .feed import parse_data
from .latency import LatencyModel
from .prices import SOURCES, PriceRecorder, listen_relay
from .recorder import Recorder
from .replaycli import expand_variants, make_bot
from .runner import BotContext, PaperVenue, _register
from .telemetry import JsonlSink

log = logging.getLogger("polysim.paper")


class RealClock:
    """Exchange-clock milliseconds from the host clock; callbacks on the loop."""

    def __init__(self, latency: LatencyModel) -> None:
        self.latency = latency
        self.loop: asyncio.AbstractEventLoop | None = None

    @property
    def now(self) -> int:
        return self.latency.local_ns_to_exch_ms(time.time_ns())

    def call_at(self, t: int, fn) -> None:
        self.loop.call_later(max(0.0, (t - self.now) / 1000), fn)


class LivePaper(Recorder):
    def __init__(self, out: Path, series: list[str], bots: dict, deposit: Decimal, record: bool,
                 settings: SimSettings | None = None, latency: LatencyModel | None = None,
                 price_sources: list[str] | None = None, price_relay: str | None = None,
                 process_ms: int = 10, book_coalesce_ms: int = 20) -> None:
        super().__init__(out / "raw", series, write_files=record)
        self.record = record
        self.price_sources = price_sources or []
        self.price_relay = price_relay
        self.latency = latency or LatencyModel()
        self.sink = JsonlSink(out / "telemetry.jsonl")
        self.ex = SimExchange(settings or SimSettings(), self.latency, self.sink, mode="paper-live")
        self.clock = RealClock(self.latency)
        self.venue = PaperVenue(self.ex, self.clock)
        self.venue.book_coalesce_ms = book_coalesce_ms
        self.n = 0
        self.relay = None  # the price relay's transport, when listening
        self._pending: collections.deque = collections.deque()  # parsed frames for the loop (thread-safe ends)
        self._drain_scheduled = False
        # The exchange resolves orders at most every ``process_ms`` of host time, not after
        # every frame: thousands of frames a second at the window rollovers, and each pass
        # walks every resting level. Outcomes go by feed timestamps and do not change;
        # answers can leave up to process_ms later.
        self.process_ms = process_ms
        self._processed_at = -(10 ** 15)
        self._process_due = False
        for bid, bot in bots.items():
            ctx = BotContext(bid, self.venue)
            ctx.client = PaperClient(self.venue, ctx)
            self.venue.bots[bid] = (bot, ctx)
            self.ex.account(bid).deposit(deposit)

    # discovery thread -> loop
    def on_market(self, slug: str, gamma: dict) -> None:
        if self.loop is not None:
            self.loop.call_soon_threadsafe(_register, self.ex, self.venue, {"slug": slug, "market": gamma})
        else:
            _register(self.ex, self.venue, {"slug": slug, "market": gamma})

    # writer thread -> loop
    def _on_frame(self, text: str, recv_ns: int) -> None:
        data = self._frame_data(text)  # parsed once, for the recorder's stats and for the bots
        if data is None:
            return
        self._frame_stats(data, recv_ns)
        if self.loop is None:
            return
        self.n += 1
        evs = parse_data(data, recv_ns, self.n)
        if evs:
            # one wake-up of the loop drains every frame parsed meanwhile (a wake-up per frame
            # costs a syscall and a loop turn, thousands a second at the window rollovers)
            self._pending.append(evs)
            if not self._drain_scheduled:
                self._drain_scheduled = True
                self.loop.call_soon_threadsafe(self._drain)

    def _drain(self) -> None:
        self._drain_scheduled = False  # first: a frame added after this schedules another drain
        while self._pending:
            self._on_events(self._pending.popleft())

    def _on_events(self, evs) -> None:
        """One frame's events (or one price record): into the exchange, then
        to the bots; the exchange resolves what it can soon after."""
        market = False
        for ev in evs:
            if not isinstance(ev, (PriceTick, WindowInfo)):
                self.ex.on_feed(ev, process=False)
                market = True
            self.venue.deliver(ev)
        if market:
            self._process_soon()

    def _process_soon(self) -> None:
        wait = self._processed_at + self.process_ms - self.clock.now
        if wait <= 0:
            self._process()
        elif not self._process_due:
            self._process_due = True
            self.loop.call_later(wait / 1000, self._process)

    def _process(self) -> None:
        self._process_due = False
        self._processed_at = self.clock.now
        self.ex.process()

    async def _ticker(self) -> None:
        """Resolve orders on quiet markets too."""
        while True:
            await asyncio.sleep(0.1)
            self._process()

    async def _bot_status(self) -> None:
        while True:
            await asyncio.sleep(60)
            if self.relay is not None:
                rl = self.relay.get_protocol()
                log.info("price relay | received %d | lost %d | socket buffer %s bytes", rl.n, rl.lost, rl.rcvbuf)
            for bid in self.venue.bots:
                acc = self.ex.account(bid)
                orders = [o for o in self.ex.orders.values() if o.bot_id == bid]
                log.info("bot %s | orders %d (open %d) | fills %d | cash %s | fees %s | errors %d", bid,
                         len(orders), len(self.ex.open_orders(bid)),
                         sum(1 for f in self.ex.fills if f.bot_id == bid), acc.cash.quantize(Decimal("0.01")),
                         acc.fees_paid, sum(1 for b, _ in self.venue.errors if b == bid))
            self.sink.flush()

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        loop.set_task_factory(asyncio.eager_task_factory)  # most bot handlers finish at once: no task each
        self.loop = loop
        self.clock.loop = loop
        for _, (bot, ctx) in self.venue.bots.items():
            if hasattr(bot, "on_start"):
                self.venue.spawn(bot.on_start(ctx), ctx.bot_id)
        extra = [asyncio.create_task(self._ticker()), asyncio.create_task(self._bot_status())]
        if self.price_sources:
            pr = PriceRecorder(self.archive.out.parent / "prices", self.price_sources, write_files=self.record,
                               on_tick=lambda ev: self._on_events([ev]))
            extra += [asyncio.create_task(pr._source(s)) for s in self.price_sources]
        self.relay = await listen_relay(self.price_relay, lambda ev: self._on_events([ev])) if self.price_relay else None
        try:
            await super().run()
        finally:
            for t in extra:
                t.cancel()
            if self.relay is not None:
                self.relay.close()
            for bot, ctx in self.venue.bots.values():
                if hasattr(bot, "on_stop"):
                    self.venue.spawn(bot.on_stop(ctx), ctx.bot_id)
            await asyncio.sleep(1.0)
            self.ex.flush_reports()
            self.sink.close()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Paper-trade bots on the live Polymarket feed")
    ap.add_argument("--bot", action="append", required=True, help="module:Class[=id]")
    ap.add_argument("--param", action="append", default=[], help="bot parameter: id.key=value")
    ap.add_argument("--out", default="data/paper")
    ap.add_argument("--series", default="5m,15m")
    ap.add_argument("--deposit", default="1000")
    ap.add_argument("--record", action="store_true", help="also record the raw feed of this run (13 GB/day)")
    ap.add_argument("--prices", default="", help=f"reference price feeds for the bots: {','.join(SOURCES)}")
    ap.add_argument("--price-relay", default=None,
                    help="host:port where a price recorder started with --relay sends its records")
    ap.add_argument("--isolated", action="store_true", help="each bot trades as if it were the only paper bot")
    ap.add_argument("--vary", action="append", default=[], help="bot parameter values to sweep: id.key=v1,v2,...")
    ap.add_argument("--guard-ms", type=int, default=50,
                    help="decide an order once its market's feed is this far past it (in-order stream: small)")
    ap.add_argument("--process-ms", type=int, default=10,
                    help="resolve orders at most this often (host ms); outcomes don't change, answers can wait this long")
    ap.add_argument("--book-coalesce-ms", type=int, default=20,
                    help="a token's level updates reach the bots' handlers at most this often (0: every one)")
    ap.add_argument("--own-models", action="store_true",
                    help="one price model per bot (default: bots with the same model settings share one)")
    args = ap.parse_args(argv)
    if not args.own_models:
        from .strategy.base import share_models
        share_models()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_dir = Path(args.out) / time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    bots = {bid: make_bot(target, kw) for target, bid, kw in expand_variants(args.bot, args.param, args.vary)}
    lp = LivePaper(run_dir, [s.strip() for s in args.series.split(",") if s.strip()], bots,
                   Decimal(args.deposit), args.record,
                   settings=SimSettings(resolve_guard_ms=args.guard_ms, quiet_market_guard_ms=2000,
                                        isolated_bots=args.isolated),
                   price_sources=[s.strip() for s in args.prices.split(",") if s.strip() in SOURCES],
                   price_relay=args.price_relay, process_ms=args.process_ms,
                   book_coalesce_ms=args.book_coalesce_ms)
    (run_dir / "run.json").write_text(json.dumps({"bots": args.bot, "bot_ids": list(bots), "params": args.param,
                                                  "vary": args.vary, "isolated": args.isolated,
                                                  "series": args.series, "deposit": args.deposit,
                                                  "record": args.record, "price_relay": args.price_relay,
                                                  "shared_models": not args.own_models}))
    log.info("paper run in %s with bots %s", run_dir, ", ".join(bots))
    asyncio.run(lp.run())


__all__ = ["LivePaper", "RealClock", "main"]

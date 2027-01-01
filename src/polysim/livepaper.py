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

While nobody can trade on Polymarket, or a stop is announced, the bots wait
(``guard``) and the paper exchange refuses orders as the real one does.

Telemetry goes to ``<out>/<run>/telemetry.jsonl``; a status line per bot is
logged every minute. Stop with Ctrl-C or ``pkill -TERM -f polysim-paper``.
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import gc
import json
import logging
import time
from decimal import Decimal
from pathlib import Path

from .api import PaperClient
from .carry import carried
from .config import SimSettings
from .engine import SimExchange
from .events import PriceTick, WindowInfo
from .feed import parse_data
from .guard import EXCHANGE, QUIET_MS, WHY, Guard, notices_in
from .health import Health
from .latency import LatencyModel
from .marks import Marks
from .prices import SOURCES, PriceRecorder, fetch_event, gamma_compact, listen_relay, parse_price
from .recorder import Recorder
from .replaycli import expand_variants, make_bot
from .runner import BotContext, PaperVenue, _register
from .telemetry import JsonlSink
from .windows import SERIES, window_start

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
                 process_ms: int = 10, book_coalesce_ms: int = 20,
                 align_prices: bool = True, owned: dict[str, Decimal] | None = None,
                 guard: Guard | None = None, exchange: str | Path | None = None) -> None:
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
        self.venue.guard = guard
        self.exchange = exchange  # the recorder's file with what the exchange announces (guard.Watch)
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
        # Price ticks wait for the market feed: when that runs late (the paper process or the
        # exchange's delivery, 1-4 s on 17 Dec), a tick that reached us now would show the bots a
        # BTC move the books they see (and the paper exchange fills against) have not had time to
        # follow: a head start nobody has live. A tick goes out once the market feed has reached the
        # moment the tick arrived, less the feed's usual delay (or after hold_max_ms at most).
        self.align_prices = align_prices
        self.mkt_ts = 0  # newest exchange time of the market feed taken in
        self._held: collections.deque = collections.deque()  # (release at market ts, held since, events)
        self.feed_delay_ms = 50
        self.hold_max_ms = 15_000
        self._process_due = False
        self.health = Health(out / "health.jsonl")  # the lag catcher: one row per 10 s
        self.venue.bot_cpu = self.health.bot_cpu  # each bot's handler time
        self.marks = Marks(self.ex, self.venue.view.books, self.venue.slug_of)  # what each fill was worth a little later
        for bid, bot in bots.items():
            ctx = BotContext(bid, self.venue)
            ctx.client = PaperClient(self.venue, ctx)
            self.venue.bots[bid] = (bot, ctx)
            # what it had when the last run stopped (carry), or a fresh deposit: its own, or the run's
            money = (owned or {}).get(bid, Decimal(str(getattr(bot, "p", {}).get("deposit") or deposit)))
            ctx.deposit = float(money)
            self.ex.account(bid).deposit(money)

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
        h = self.health
        h.backlog = len(self._pending)
        while self._pending:
            evs = self._pending.popleft()
            ev = evs[0]
            now_ns = time.time_ns()  # per frame: in a long drain the later frames waited longer
            h.frame(getattr(ev, "ts", 0), getattr(ev, "recv_ns", 0) or now_ns, now_ns)
            self.venue.host_lag_ms = h.lag_now
            self._on_events(evs)

    def _on_price(self, evs) -> None:
        """A price record from the relay or a source: held until the market feed catches up."""
        if not self.align_prices:
            return self._on_events(evs)
        now = self.clock.now
        if self._held or self.mkt_ts < now - self.feed_delay_ms:
            self._held.append((now - self.feed_delay_ms, now, evs))
            self._release()
        else:
            self._on_events(evs)

    async def _running_windows(self, fetch=fetch_event, every_s: float = 20.0) -> None:
        """The official price to beat of the windows already running at the start. The relay sends
        each number once, when it comes out: without this the bots of hourly windows sat out the
        rest of the hour after every restart."""
        ends = {}
        for name in self.series:
            prefix, step = SERIES[name]
            start = window_start(time.time(), step)
            ends[f"{prefix}-{start}"] = start + step
        while ends:
            for slug, end in list(ends.items()):
                if time.time() >= end:
                    del ends[slug]
                    continue
                try:
                    ev = await asyncio.to_thread(fetch, slug)
                except Exception as e:  # asked again in the next round
                    log.warning("price to beat of %s: %s", slug, e)
                    continue
                c = gamma_compact(ev) if ev else {}
                if c.get("priceToBeat") is not None:
                    del ends[slug]
                    self._on_price(parse_price("gamma", json.dumps(c), time.time_ns()))
            if ends:
                await asyncio.sleep(every_s)

    def _release(self) -> None:
        now = None
        while self._held:
            at, since, evs = self._held[0]
            if self.mkt_ts < at:
                now = self.clock.now if now is None else now
                if now - since < self.hold_max_ms:
                    break
            self._held.popleft()
            self._on_events(evs)

    def _on_events(self, evs) -> None:
        """One frame's events (or one price record): into the exchange, then
        to the bots; the exchange resolves what it can soon after."""
        market = False
        for ev in evs:
            if not isinstance(ev, (PriceTick, WindowInfo)):
                self.ex.on_feed(ev, process=False)
                market = True
                if ev.ts > self.mkt_ts:
                    self.mkt_ts = ev.ts
            self.venue.deliver(ev)
        if market:
            if self.marks.next <= self.mkt_ts:
                self.marks.look(self.mkt_ts)
            self._process_soon()
            if self._held:
                self._release()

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

    async def _heartbeat(self) -> None:
        """Beats every 50 ms: a late beat is a stall of the whole process."""
        t = time.monotonic()
        while True:
            await asyncio.sleep(0.05)
            now = time.monotonic()
            self.health.beat((now - t - 0.05) * 1000)
            t = now
            if not self._pending:
                self.venue.host_lag_ms = 0.0  # nothing waiting: we are not behind

    async def _guard(self) -> None:
        """The announcements come from the recorder; whether others trade, this program hears itself."""
        g, was, n = self.venue.guard, "", 0
        while True:
            if self.exchange and n % 10 == 0:
                g.notices = await asyncio.to_thread(notices_in, self.exchange)
            why, n = g.why(self.clock.now, self.venue.view.seen_ts), n + 1
            if why != was:
                log.info("Polymarket: %s", f"{WHY[why]}, the bots wait" if why else "open")
                was = why
            await asyncio.sleep(0.5)

    async def run_once(self) -> None:
        try:
            await super().run_once()
        finally:
            self.ex.last_trade = None  # that nobody is heard to trade means nothing now
            if self.venue.guard is not None:
                self.venue.guard.cut(self.clock.now)

    async def _health(self) -> None:
        n = 0
        while True:
            await asyncio.sleep(self.health.every_s)
            r = self.health.row()
            n += 1
            if r.get("lag"):
                log.warning("lag | cause %s | %s", r.get("cause"), json.dumps(r))
            elif n % 6 == 0:
                log.info("lag | own p50/p90/max %s ms | feed %s ms | stall %s ms | gc %s ms | cpu %s | load %s",
                         r["own_ms"], r["feed_ms"], r["stall_ms"], r["gc_ms"], r["cpu"], r["load"])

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
                         self.ex.fill_counts[bid], acc.cash.quantize(Decimal("0.01")),
                         acc.fees_paid, sum(1 for b, _ in self.venue.errors if b == bid))
            self.sink.flush()

    def mem_stats(self, types: bool = False) -> dict:
        """Sizes of what a long paper run keeps (logged every 10 minutes; with
        ``types`` also the most common object types, on SIGUSR1)."""
        ex, h = self.ex, self.ex.hist
        out = {"orders": len(ex.orders), "fills": len(ex.fills), "markets": len(ex.markets),
               "resting": len(ex.resting), "open_reports": len(ex._open_reports),
               "hist_levels": len(h.levels), "hist_changes": sum(len(lv.changes) for lv in h.levels.values()),
               "hist_trades": sum(len(x) for x in h.trades.values()), "hist_gaps": len(h.gaps),
               "applied_prints": sum(len(x) for x in h._applied_prints.values()),
               "race_takes": sum(len(x) for x in ex.depletion.takes.values()) if hasattr(ex.depletion, "takes") else None,
               "view_books": len(self.venue.view.books), "held_prices": len(self._held)}
        for bid, (bot, _) in self.venue.bots.items():
            out[f"bot {bid}"] = {k: len(v) for k, v in vars(bot).items()
                                 if isinstance(v, (dict, list, set, collections.deque)) and len(v) > 50}
        try:
            import resource

            out["maxrss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
        except ImportError:  # pragma: no cover
            pass
        if types:
            import gc

            counts: dict[str, int] = {}
            for o in gc.get_objects():
                t = type(o).__name__
                counts[t] = counts.get(t, 0) + 1
            out["types"] = dict(sorted(counts.items(), key=lambda kv: -kv[1])[:25])
        return out

    def _forget_books(self) -> int:
        """Drop the bots' books of markets whose history the exchange already
        forgot (resolved over ten minutes ago). Bots look books up with .get."""
        books = self.venue.view.books
        gone = [a for a in books if getattr(self.ex.asset_market.get(a), "forgotten", False)]
        for a in gone:
            del books[a]
        return len(gone)

    async def _mem_status(self) -> None:
        while True:
            await asyncio.sleep(600)
            self._forget_books()
            gc.collect()
            log.info("memory | %s", json.dumps(self.mem_stats()))

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        try:
            import signal

            loop.add_signal_handler(signal.SIGUSR1,
                                    lambda: log.info("memory+types | %s", json.dumps(self.mem_stats(types=True))))
        except (NotImplementedError, RuntimeError, ValueError):  # pragma: no cover - not on the main thread
            pass
        loop.set_task_factory(asyncio.eager_task_factory)  # most bot handlers finish at once: no task each
        self.loop = loop
        self.clock.loop = loop
        for _, (bot, ctx) in self.venue.bots.items():
            if hasattr(bot, "on_start"):
                self.venue.spawn(bot.on_start(ctx), ctx.bot_id)
        extra = [asyncio.create_task(self._ticker()), asyncio.create_task(self._bot_status()),
                 asyncio.create_task(self._mem_status()), asyncio.create_task(self._health()),
                 asyncio.create_task(self._heartbeat())]
        if self.venue.guard is not None:
            extra.append(asyncio.create_task(self._guard()))
        # Garbage collector: the start-up objects never move again (gc.freeze), and full
        # collections run rarely (one per 10 min in _mem_status): each walked ~450k objects of
        # book history, a 0.1-0.2 s stop, several a minute.
        gc.collect()
        gc.freeze()
        gc.set_threshold(10_000, 20, 1000)
        self.health.watch_gc()
        if self.price_sources:
            pr = PriceRecorder(self.archive.out.parent / "prices", self.price_sources, write_files=self.record,
                               on_tick=lambda ev: self._on_price([ev]))
            extra += [asyncio.create_task(pr._source(s)) for s in self.price_sources]
        if self.price_relay:
            self.relay = await listen_relay(self.price_relay, lambda ev: self._on_price([ev]))
            extra.append(asyncio.create_task(self._running_windows()))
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
    ap.add_argument("--carry", action="store_true",
                    help="every bot goes on with what it owned when the last run stopped; new ones get the deposit")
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
    ap.add_argument("--no-align-prices", action="store_true",
                    help="give price ticks to the bots at once, even while the market feed runs late")
    ap.add_argument("--exchange", default=EXCHANGE,
                    help="where the recorder writes what Polymarket announces (polysim-record --exchange)")
    ap.add_argument("--no-guard", action="store_true",
                    help="trade on while nobody else does (always so without the 5m windows: only there somebody trades every few seconds)")
    ap.add_argument("--own-models", action="store_true",
                    help="one price model per bot (default: bots with the same model settings share one)")
    args = ap.parse_args(argv)
    if not args.own_models:
        from .strategy.base import share_models
        share_models()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_dir = Path(args.out) / time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    bots = {bid: make_bot(target, kw) for target, bid, kw in expand_variants(args.bot, args.param, args.vary)}
    owned = carried(Path(args.out), bots) if args.carry else {}
    series = [s.strip() for s in args.series.split(",") if s.strip()]
    guarded = "5m" in series and not args.no_guard
    lp = LivePaper(run_dir, series, bots, Decimal(args.deposit), args.record,
                   settings=SimSettings(resolve_guard_ms=args.guard_ms, quiet_market_guard_ms=2000,
                                        isolated_bots=args.isolated, halt_ms=QUIET_MS if guarded else 0),
                   guard=Guard() if guarded else None, exchange=args.exchange,
                   price_sources=[s.strip() for s in args.prices.split(",") if s.strip() in SOURCES],
                   price_relay=args.price_relay, process_ms=args.process_ms,
                   book_coalesce_ms=args.book_coalesce_ms, align_prices=not args.no_align_prices, owned=owned)
    (run_dir / "run.json").write_text(json.dumps({"bots": args.bot, "bot_ids": list(bots), "params": args.param,
                                                  "vary": args.vary, "isolated": args.isolated,
                                                  "series": args.series, "deposit": args.deposit,
                                                  "carried": {b: str(v) for b, v in owned.items()},
                                                  "record": args.record, "price_relay": args.price_relay,
                                                  "shared_models": not args.own_models, "guard": guarded}))
    log.info("paper run in %s with bots %s", run_dir, ", ".join(bots))
    if args.carry:
        log.info("balances carried over: %s; with a fresh deposit: %s", ", ".join(f"{b} {v}" for b, v in owned.items()) or "none",
                 ", ".join(b for b in bots if b not in owned) or "none")
    asyncio.run(lp.run())


__all__ = ["LivePaper", "RealClock", "main"]

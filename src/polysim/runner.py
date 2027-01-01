"""Run async bots against the paper exchange.

A bot is an object with any of these coroutine methods (and optionally a
plain ``accepts(ev) -> bool`` to skip market events it does not need):

    async def on_start(self, ctx)
    async def on_market_event(self, ctx, ev)     # BookSnapshot, LevelUpdate, TradePrint, ...
    async def on_user_event(self, ctx, msg)      # order and trade updates (user channel)
    async def on_stop(self, ctx)

A bot may also have a plain ``on_market_event_sync(ctx, ev) -> bool`` for
the part of an event that needs no waiting (it replaces ``accepts``):
``on_market_event`` then runs only for events where it returned True. Most
events need no order, and a task per event and bot is the costly part of a
replay at thousands of events a second.

``ctx`` gives it ``ctx.client`` (the SDK order methods, see ``api.py``),
``ctx.now_ms()`` (exchange clock), ``await ctx.sleep(ms)``, ``ctx.book(asset)``
(its own order book, built from the events it has received) and
``ctx.markets`` (market id -> token ids, outcomes), ``ctx.windows`` (slug ->
the latest official ``WindowInfo``) and ``ctx.log(table, **fields)`` for the
bot's own telemetry rows. The same bot code runs live, where these come from
the real feed and the SDK client.

Replays run on a virtual clock: a bot handler costs no time unless the bot
says so (``think_ms``), and every wait (an order answer, a sleep) jumps the
clock. Each market event reaches the bot at the time it was received when
recorded (``feed_delay_ms=None``) or at exchange time plus a fixed delay, to
model a better-placed server. The exchange is fed ahead of the bots' clock so
that it knows what the feed did after each order, but it decides nothing
before the bots' clock reaches that point, so orders from different bots
are matched in the order they arrive. "Ahead" counts in exchange time as well
as receive time: when the recording lagged (a slow link, 30 s at times on
14 Dec), messages are read until their exchange time is past the bots'
clock, so a bot with a short ``feed_delay_ms`` sees the book as it was, not
as the late recording had it. Stretches the recording misses (a seq gap or a
dropped connection, until the next full book) are feed holes: orders that
arrive in one are refused (``engine.ERR_FEED_GAP``) and every hole is
written as a ``feed_gap`` record.
"""

from __future__ import annotations

import asyncio
import heapq
import itertools
import json
import time
from time import perf_counter
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from .api import (AcceptedOrder, CancelOrdersResponse, PaperClient, RejectedOrder, answer_from_reply,
                  open_order_view)
from .config import rules_of
from .engine import SimExchange
from .events import BID, BookSnapshot, FeedEvent, LevelUpdate, PriceTick, TradePrint, WindowInfo
from .feed import frame_data, parse_data, read_records
from .guard import Guard
from .prices import parse_price
from .orders import Order
from .units import MICRO
from .windows import slug_window


# ------------------------------------------------------------------ clock
class VirtualClock:
    """Time for a replay: a heap of callbacks; ``now`` jumps to the next one."""

    def __init__(self, start_ms: int = 0) -> None:
        self.now = start_ms
        self._heap: list[tuple[int, int, Callable[[], None]]] = []
        self._seq = itertools.count()

    def call_at(self, t: int, fn: Callable[[], None]) -> None:
        heapq.heappush(self._heap, (max(t, self.now), next(self._seq), fn))

    def next_time(self) -> int | None:
        return self._heap[0][0] if self._heap else None

    def pop_due(self, t: int) -> list[Callable[[], None]]:
        out = []
        while self._heap and self._heap[0][0] <= t:
            out.append(heapq.heappop(self._heap)[2])
        return out


# ------------------------------------------------------------- bot side
class LocalBook:
    """A bot's view of one token's book, from the events it has received."""

    def __init__(self) -> None:
        self.bids: dict[int, int] = {}
        self.asks: dict[int, int] = {}
        self.ts = 0

    def apply(self, ev: FeedEvent) -> None:
        if isinstance(ev, BookSnapshot):
            self.bids = {p: s for p, s in ev.bids if s > 0}
            self.asks = {p: s for p, s in ev.asks if s > 0}
        elif isinstance(ev, LevelUpdate):
            side = self.bids if ev.side == BID else self.asks
            if ev.size_u > 0:
                side[ev.price_u] = ev.size_u
            else:
                side.pop(ev.price_u, None)
        self.ts = max(self.ts, ev.ts)

    @property
    def best_bid(self) -> int | None:
        return max(self.bids) if self.bids else None

    @property
    def best_ask(self) -> int | None:
        return min(self.asks) if self.asks else None


class FeedView:
    """What bots have received: books, latest reference prices, official
    window numbers, and the newest exchange time seen. Bots that get the
    same events at the same time (every bot of a run) share one view, so
    each event is applied once, not once per bot."""

    def __init__(self) -> None:
        self.books: dict[str, LocalBook] = {}
        self.prices: dict[str, PriceTick] = {}  # latest reference price per source
        self.windows: dict[str, WindowInfo] = {}  # slug -> latest official window numbers
        self.seen_ts = 0  # newest exchange ts received
        self.seen_recv = 0  # when it was received (exchange clock)

    def received(self, ev: FeedEvent, now_ms: int) -> None:
        t = type(ev)
        if t is PriceTick:  # another clock: not part of the exchange timeline
            self.prices[ev.source] = ev
            return
        if t is WindowInfo:
            self.windows[ev.asset] = ev
            return
        b = self.books.get(ev.asset)
        if b is None:
            b = self.books[ev.asset] = LocalBook()
        b.apply(ev)
        if ev.ts >= self.seen_ts:
            self.seen_ts = ev.ts
            self.seen_recv = now_ms


@dataclass
class BotContext:
    bot_id: str
    venue: PaperVenue
    think_ms: int = 0  # added to every send: the bot's own compute time
    view: FeedView | None = None  # None: the venue's shared view
    client: Any = None
    deposit: float | None = None  # what the bot starts with, where the venue is on paper

    def __post_init__(self) -> None:
        if self.view is None:
            self.view = self.venue.view

    def host_lag_ms(self) -> float:
        """How far our own process is behind the feed right now (live paper; 0 in replays)."""
        return getattr(self.venue, "host_lag_ms", 0.0)

    def closed(self) -> str:
        """Why nothing new should go to the exchange right now ("" when all is well): see ``guard``."""
        g = self.venue.guard
        return g.why(self.now_ms(), self.view.seen_ts) if g is not None else ""

    def trouble(self, e: Exception) -> None:
        """An order of ours met this instead of an answer: no bot sends another one at once."""
        if self.venue.guard is not None:
            self.venue.guard.refused(self.now_ms(), getattr(e, "status", 0), getattr(e, "retry_after", None))

    @property
    def seen_ts(self) -> int:
        return self.view.seen_ts

    @property
    def seen_recv(self) -> int:
        return self.view.seen_recv

    @property
    def books(self) -> dict[str, LocalBook]:
        return self.view.books

    @property
    def prices(self) -> dict[str, PriceTick]:
        return self.view.prices

    @property
    def windows(self) -> dict[str, WindowInfo]:
        return self.view.windows

    @property
    def markets(self) -> dict[str, dict]:
        return self.venue.markets

    def now_ms(self) -> int:
        return self.venue.now_ms()

    async def sleep(self, ms: float) -> None:
        await self.venue.sleep_ms(ms)

    def book(self, asset: str) -> LocalBook:
        b = self.view.books.get(asset)
        if b is None:
            b = self.view.books[asset] = LocalBook()
        return b

    def tick(self, asset: str) -> float:
        """The market's price step now: 0.01, or 0.001 once it has gone near 0 or 1. Prices of orders must lie on it."""
        return self.venue.ex.rules_for(asset, self.now_ms()).tick_u / MICRO

    def log(self, table: str, **fields) -> None:
        """One telemetry row of the bot's own (features, decisions, ...),
        written next to the exchange's records with bot_id, ts and mode."""
        self.venue.ex._emit(table, bot_id=self.bot_id, ts=self.now_ms(), **fields)

    def _received(self, ev: FeedEvent) -> None:
        """For a context with a view of its own; shared views get each event once from the venue."""
        self.view.received(ev, self.venue.now_ms())


# ---------------------------------------------------------------- venue
class PaperVenue:
    """The paper exchange as the bots' client sees it: orders and cancels go
    out with a network leg each way; answers come back when decided."""

    def __init__(self, ex: SimExchange, clock: VirtualClock, sign_ms: int = 1, user_feed_delay_ms: int = 50) -> None:
        self.ex = ex
        self.clock = clock
        self.sign_ms = sign_ms  # SDK signing before the request leaves
        self.host_lag_ms = 0.0  # live paper: how far behind the feed our process is (see livepaper)
        self.bot_cpu: dict[str, float] | None = None  # live paper: seconds each bot's handlers took
        self.user_feed_delay_ms = user_feed_delay_ms
        self.markets: dict[str, dict] = {}
        self.outcomes: dict[str, str] = {}
        self.slug_of: dict[str, str] = {}  # token -> market slug
        self.bots: dict[str, tuple[Any, BotContext]] = {}
        self._targets_key: tuple | None = None
        self._targets_list: list = []
        self.view = FeedView()  # what the bots have received (shared)
        self._ids = itertools.count(1)
        self._order_waiters: dict[str, asyncio.Future] = {}
        self._cancel_waiters: dict[str, tuple[asyncio.Future, dict, int]] = {}
        self._cancel_batches: dict[int, dict] = {}
        self._active = 0
        self.settle_timeout_s = 5.0
        self.errors: list[tuple[str, BaseException]] = []
        # Live paper: a token's level updates reach the bots' handlers at most once per this many ms
        # (their book view, and the exchange's, still take every update). The current 5m book changes
        # ~5k levels/s (17 Dec), each bot evaluates at most every 250 ms: the rest only costs CPU.
        self.book_coalesce_ms = 0
        self._book_sent: dict[str, int] = {}
        self.guard: Guard | None = None  # whether the exchange is open; None: taken for granted
        ex.listen(self._on_record)

    # ---------------------------------------------------------- clock
    def now_ms(self) -> int:
        return self.clock.now

    async def sleep_ms(self, ms: float) -> None:
        fut = asyncio.get_running_loop().create_future()
        self.clock.call_at(self.clock.now + max(0, int(round(ms))), lambda: self._wake(fut, None))
        await self._wait(fut)

    async def round_trip(self) -> None:
        lat = self.ex.latency
        await self.sleep_ms(lat.sample_order_leg_ms() + lat.sample_order_leg_ms())

    async def _wait(self, fut: asyncio.Future):
        """A bot task waits on the venue: it no longer counts as running until
        ``_wake`` resolves its future (which counts it again at once, before
        the task resumes, so ``settle`` waits for it)."""
        self._active -= 1
        return await fut

    def _wake(self, fut: asyncio.Future, value) -> None:
        if not fut.done():
            self._active += 1
            fut.set_result(value)

    def _targets(self) -> list:
        """(bot, ctx, sync hook, async hook) per bot, looked up once."""
        key = tuple(self.bots)
        if self._targets_key != key:
            self._targets_key = key
            self._targets_list = [(bot, ctx, getattr(bot, "on_market_event_sync", None),
                                   getattr(bot, "on_market_event", None)) for bot, ctx in self.bots.values()]
        return self._targets_list

    def deliver(self, ev: FeedEvent) -> None:
        """A market event or reference price reaches the bots now."""
        now = self.now_ms()
        self.view.received(ev, now)
        quiet = False
        if self.book_coalesce_ms and type(ev) is LevelUpdate:
            if now - self._book_sent.get(ev.asset, -10**15) < self.book_coalesce_ms:
                quiet = True
            else:
                self._book_sent[ev.asset] = now
        elif type(ev) is TradePrint and self.guard is not None:
            self.guard.trade(ev.ts)
        cpu = getattr(self, "bot_cpu", None)
        for bot, ctx, sync, h in self._targets():
            if ctx.view is not self.view:
                ctx._received(ev)
            elif quiet:
                continue
            if cpu is not None:
                t0 = perf_counter()
                self._deliver_one(bot, ctx, sync, h, ev)
                cpu[ctx.bot_id] = cpu.get(ctx.bot_id, 0.0) + perf_counter() - t0
            else:
                self._deliver_one(bot, ctx, sync, h, ev)

    def _deliver_one(self, bot, ctx, sync, h, ev) -> None:
        if sync is not None:
            try:
                due = sync(ctx, ev)
            except Exception as e:  # as in spawn: a bot bug must not stop the other bots
                self.errors.append((ctx.bot_id, e))
                self.ex._emit("bot_error", bot_id=ctx.bot_id, error=repr(e), ts=self.now_ms())
                return
            if due and h is not None:
                self.spawn(h(ctx, ev), ctx.bot_id)  # eager tasks: runs here until its first wait
        elif h is not None:
            acc = getattr(bot, "accepts", None)
            if acc is None or acc(ev):
                self.spawn(h(ctx, ev), ctx.bot_id)

    def spawn(self, coro, bot_id: str = "") -> None:
        self._active += 1

        async def run():
            try:
                await coro
            except Exception as e:  # a bot bug must not stop the other bots
                self.errors.append((bot_id, e))
                self.ex._emit("bot_error", bot_id=bot_id, error=repr(e), ts=self.now_ms())
            finally:
                self._active -= 1

        asyncio.get_running_loop().create_task(run())

    async def settle(self) -> None:
        """Let bot tasks run until each one finishes or waits on the venue.
        A bot that waits on anything else (asyncio.sleep, a network call)
        would stall the virtual clock: after ``settle_timeout_s`` of wall
        time that is reported as an error."""
        n = 0
        t0 = None
        while self._active > 0:
            await asyncio.sleep(0)
            n += 1
            if n % 1000 == 0:
                t0 = t0 or time.monotonic()
                if time.monotonic() - t0 > self.settle_timeout_s:
                    raise RuntimeError("a bot is awaiting something outside the paper venue "
                                       "(use ctx.sleep / ctx.client, not asyncio.sleep or network calls)")

    # --------------------------------------------------------- orders
    async def send_order(self, ctx: BotContext, o: Order) -> AcceptedOrder | RejectedOrder:
        o.order_id = f"0xpaper{next(self._ids):08x}"
        o.seen_ts = ctx.seen_ts
        o.seen_feed_delay_ms = max(0, ctx.seen_recv - ctx.seen_ts)
        o.send_ts = self.now_ms() + ctx.think_ms + self.sign_ms
        fut = asyncio.get_running_loop().create_future()
        self._order_waiters[o.order_id] = fut
        self.ex.submit(o)
        reply = await self._wait(fut)
        # when the bot had its answer, against when it sent: the latency it lives with
        self.ex._emit("answer_seen", bot_id=ctx.bot_id, order_id=o.order_id, send_ts=o.send_ts,
                      decided_ts=reply["ts"], seen_ts=self.now_ms(), wait_ms=self.now_ms() - o.send_ts,
                      status=reply["status"] or "rejected")
        if self.guard is not None:
            self.guard.answered(self.now_ms(), self.now_ms() - o.send_ts)
        return answer_from_reply(reply)

    async def send_cancel(self, ctx: BotContext, ids: list[str] | None) -> CancelOrdersResponse:
        send = self.now_ms() + ctx.think_ms + self.sign_ms
        leg = self.ex.latency.sample_order_leg_ms()
        if ids is None:
            ids = [o.order_id for o in self.ex.open_orders(ctx.bot_id)]
        batch = {"canceled": [], "not_canceled": {}, "left": 0, "ts": send + leg}
        fut = asyncio.get_running_loop().create_future()
        for oid in ids:
            reason = self.ex.cancel(ctx.bot_id, oid, send, leg_ms=leg)
            if reason:
                batch["not_canceled"][oid] = reason
            else:
                batch["left"] += 1
                self._cancel_waiters[oid] = (fut, batch, send + leg)
        if batch["left"] == 0:
            self._deliver(batch["ts"], lambda: self._wake(fut, batch))
        resp = await self._wait(fut)
        return CancelOrdersResponse(canceled=tuple(resp["canceled"]), not_canceled=dict(resp["not_canceled"]))

    def _deliver(self, decided_ts: int, fn: Callable[[], None]) -> None:
        """Answers travel back over one network leg."""
        self.clock.call_at(decided_ts + self.ex.latency.sample_order_leg_ms(), fn)

    def _on_record(self, rec: dict) -> None:
        t = rec.get("type")
        if t == "order_reply":
            fut = self._order_waiters.pop(rec["client_order"], None)
            if fut is not None:
                self._deliver(rec["ts"], lambda: self._wake(fut, rec))
        elif t == "cancel_reply":
            w = self._cancel_waiters.pop(rec["order_id"], None)
            if w is not None:
                fut, batch, _ = w
                if rec["canceled"]:
                    batch["canceled"].append(rec["order_id"])
                else:
                    batch["not_canceled"][rec["order_id"]] = rec["reason"]
                batch["left"] -= 1
                if batch["left"] == 0:
                    self._deliver(rec["ts"], lambda: self._wake(fut, batch))
        if rec.get("bot_id") in self.bots and t in ("fill", "order_live", "order_done"):
            self._user_event(rec)

    def _user_event(self, rec: dict) -> None:
        bot, ctx = self.bots[rec["bot_id"]]
        if not hasattr(bot, "on_user_event"):
            return
        msg = user_message(rec, self.ex)
        ts = rec.get("ts") or self.now_ms()
        self.clock.call_at(ts + self.user_feed_delay_ms,
                           lambda: self.spawn(bot.on_user_event(ctx, msg), ctx.bot_id))

    # ----------------------------------------------------------- reads
    async def rest_book(self, asset: str, side: str) -> list[tuple[int, int]]:
        """GET /book: the real book as the server has it half a round trip
        from now, best price first; the answer arrives a full round trip later."""
        lat = self.ex.latency
        t = self.now_ms() + lat.sample_order_leg_ms()
        hist = self.ex.hist
        levels = [(p, hist.level(asset, side, p).size_at(t)) for p in hist.prices(asset, side)]
        levels = [(p, s) for p, s in levels if s > 0]
        levels.sort(key=lambda x: x[0], reverse=(side == BID))
        await self.sleep_ms(t - self.now_ms() + lat.sample_order_leg_ms())
        return levels

    def open_order_view(self, o: Order):
        return open_order_view(o, outcome=self.outcomes.get(o.asset, ""))


def user_message(rec: dict, ex: SimExchange) -> dict:
    """An engine record as a user-channel message (shape after the NEX docs:
    order events PLACEMENT / UPDATE / CANCELLATION, trades MATCHED)."""
    t = rec["type"]
    if t == "fill":
        return {"event_type": "trade", "status": "MATCHED", "id": rec["trade_id"], "order_id": rec["order_id"],
                "asset_id": rec["asset"], "side": rec["side"], "price": str(Decimal(rec["price_u"]) / 1_000_000),
                "size": str(Decimal(rec["size_u"]) / 1_000_000), "trader_side": rec["liquidity"].upper(),
                "fee": rec.get("fee", "0"), "timestamp": rec["ts"], "transaction_hash": ""}
    o = ex.orders[rec["order_id"]]
    kind = "PLACEMENT" if t == "order_live" else ("UPDATE" if rec.get("status") == "matched" and o.reply and
                                                  o.reply.get("status") == "live" else "CANCELLATION")
    return {"event_type": "order", "type": kind, "id": o.order_id, "asset_id": o.asset, "side": o.side,
            "price": str(Decimal(o.price_u) / 1_000_000), "original_size": str(Decimal(o.size_u) / 1_000_000),
            "size_matched": str(Decimal(o.filled_u) / 1_000_000),
            "status": {"live": "LIVE", "matched": "MATCHED", "cancelled": "CANCELED", "expired": "CANCELED",
                       "invalid": "INVALID"}.get(o.status, o.status.upper()),
            "timestamp": rec.get("ts")}


# ---------------------------------------------------------------- replay
async def replay_bots(paths: list[str] | list[Path], bots: dict[str, Any], ex: SimExchange | None = None,
                      deposit: Decimal = Decimal("1000"), feed_delay_ms: int | None = None,
                      think_ms: int = 0, lookahead_ms: int = 5000, raise_errors: bool = True,
                      price_paths: list[str] | list[Path] | None = None,
                      settle_timeout_s: float = 5.0, guard: Guard | None = None) -> SimExchange:
    """Replay archives with async bots on a virtual clock. Returns the exchange
    (telemetry in ``ex.sink``). A bot's exception is logged as ``bot_error``
    and, with ``raise_errors``, raised once the replay has finished.
    ``price_paths``: price recordings (``polysim-record-prices``), merged by
    receive time; bots get ``PriceTick`` events when they were received.
    ``guard``: holds the bots back while nobody can trade, as live."""
    loop = asyncio.get_running_loop()
    factory = loop.get_task_factory()
    # A bot's handler usually returns without waiting on anything: run it at
    # once instead of scheduling a task for every event and bot.
    loop.set_task_factory(asyncio.eager_task_factory)
    try:
        return await _replay(paths, bots, ex, deposit, feed_delay_ms, think_ms, lookahead_ms, raise_errors,
                             price_paths, settle_timeout_s, guard)
    finally:
        loop.set_task_factory(factory)


async def _replay(paths, bots, ex, deposit, feed_delay_ms, think_ms, lookahead_ms, raise_errors, price_paths,
                  settle_timeout_s, guard) -> SimExchange:
    ex = ex or SimExchange(mode="replay")
    clock = VirtualClock()
    venue = PaperVenue(ex, clock)
    venue.settle_timeout_s = settle_timeout_s
    venue.guard = guard
    if ex.settings.halt_ms:  # whether an order met a stop shows only once it is this long
        lookahead_ms = max(lookahead_ms, ex.settings.halt_ms + 1000)
    for bid, bot in bots.items():
        ctx = BotContext(bid, venue, think_ms=think_ms)
        ctx.client = PaperClient(venue, ctx)
        venue.bots[bid] = (bot, ctx)
        ex.account(bid).deposit(deposit)

    records = iter(read_records(paths)) if not price_paths else \
        heapq.merge(read_records(paths), *(_tagged(read_records(g)) for g in _families(price_paths)),
                    key=lambda r: r.get("recv_ns", 0))
    fed_until = None  # recv time (exchange clock) of the last record fed
    fed_exch = None  # newest exchange time of a market message fed
    n = 0
    started = False

    def market_live(mk: str) -> bool:
        """False once the market's window has closed (slug btc-updown-5m-<start>)."""
        w = slug_window(venue.slug_of.get(mk, ""))
        return w is None or sum(w) * 1000 > ex.hist.watermark

    def emit_holes() -> None:
        for mk, a, b, kind in ex.hist.drain_new_holes():
            ex._emit("feed_gap", asset=mk, slug=venue.slug_of.get(mk, ""), start=a, end=b, ms=b - a, kind=kind)

    def deliver(evs: list[FeedEvent]) -> Callable[[], None]:
        def fn():
            for ev in evs:
                venue.deliver(ev)
        return fn

    def feed_more(until: int | None) -> bool:
        """Feed records until one is received after ``until`` and the market
        feed's exchange time is past it too. False at the end."""
        nonlocal fed_until, fed_exch, n
        for rec in records:
            ctl = rec.get("ctl")
            if ctl == "market":
                _register(ex, venue, rec)
                continue
            if ctl in ("disconnected", "stopped") and "_price" not in rec:  # the market recorder's link dropped
                ex.hist.disconnect(live=market_live)
                ex.last_trade = None  # that nobody is heard to trade means nothing now
                if guard is not None:
                    at = ex.latency.local_ns_to_exch_ms(rec.get("recv_ns", 0))
                    clock.call_at(at, lambda at=at: guard.cut(at))
                continue
            if "raw" not in rec and "data" not in rec:
                continue
            n += 1
            recv_ms = ex.latency.local_ns_to_exch_ms(rec.get("recv_ns", 0))
            if "src" in rec:  # a reference price: to the bots only, when it was received
                evs = parse_price(rec["src"], rec["raw"], rec.get("recv_ns", 0), n)
                if evs:
                    clock.call_at(recv_ms, deliver(evs))
                fed_until = recv_ms
                continue
            batch: list[FeedEvent] = []  # the frame's events that reach the bots at the same time
            batch_at = None
            for ev in parse_data(frame_data(rec) or [], rec.get("recv_ns", 0), n):
                ex.on_feed(ev, process=False)
                at = recv_ms if feed_delay_ms is None else ev.ts + feed_delay_ms
                if at != batch_at and batch:
                    clock.call_at(batch_at, deliver(batch))
                    batch = []
                batch_at = at
                batch.append(ev)
                if fed_exch is None or ev.ts > fed_exch:
                    fed_exch = ev.ts
            if batch:
                clock.call_at(batch_at, deliver(batch))
            fed_until = recv_ms
            if until is not None and recv_ms > until and (fed_exch is None or fed_exch > until):
                return True
        return False

    def fed_ahead() -> int | None:
        """How far the feed is known: receive and exchange time both."""
        if fed_until is None or fed_exch is None:
            return fed_until
        return min(fed_until, fed_exch)

    more = feed_more(-1)  # the first record sets the clock
    if fed_until is not None:
        clock.now = clock.next_time() or fed_until
    while True:
        t = clock.next_time()
        q = ex.next_queue_time()
        if q is not None and (t is None or q < t):
            t = q
        ahead = fed_ahead()
        if more and (t is None or ahead is None or ahead < t + lookahead_ms):
            more = feed_more((t if t is not None else ahead or 0) + 2 * lookahead_ms)  # in chunks
            emit_holes()
            continue
        if t is None:
            break
        clock.now = max(clock.now, t)
        ex.process(watermark=clock.now)
        if not started:
            started = True
            for bot, ctx in venue.bots.values():
                if hasattr(bot, "on_start"):
                    venue.spawn(bot.on_start(ctx), ctx.bot_id)
            await venue.settle()
        for fn in clock.pop_due(clock.now):
            fn()
            await venue.settle()
    ex.process(watermark=ex.hist.watermark)
    emit_holes()
    for mk, (a, kind) in ex.hist.gap_open.items():  # still open when the recording ends
        ex._emit("feed_gap", asset=mk, slug=venue.slug_of.get(mk, ""), start=a, end=ex.hist.watermark,
                 ms=ex.hist.watermark - a, kind=kind, open=True)
    for bot, ctx in venue.bots.values():
        if hasattr(bot, "on_stop"):
            venue.spawn(bot.on_stop(ctx), ctx.bot_id)
    await venue.settle()
    ex.flush_reports()
    if venue.errors and raise_errors:
        bot_id, err = venue.errors[0]
        raise RuntimeError(f"bot {bot_id!r} raised {err!r} ({len(venue.errors)} errors in total)") from err
    return ex


def _tagged(records):
    """Records of a price file, marked so that their control lines are not
    taken for the market recorder's."""
    for r in records:
        r["_price"] = 1
        yield r


def _families(paths) -> list[list[Path]]:
    """Group files by name before the date (prices-..., official-...): each
    group is in time order on its own and the groups are merged by time."""
    groups: dict[str, list[Path]] = {}
    for p in map(Path, paths):
        stem = p.name.split("-2", 1)[0]
        groups.setdefault(stem, []).append(p)
    return list(groups.values())


def _register(ex: SimExchange, venue: PaperVenue, rec: dict) -> None:
    m = rec.get("market") or {}
    ids = m.get("clobTokenIds")
    ids = json.loads(ids) if isinstance(ids, str) else (ids or [])
    outs = m.get("outcomes")
    outs = json.loads(outs) if isinstance(outs, str) else (outs or [])
    cid = m.get("conditionId") or rec.get("slug", "")
    if not ids or cid in ex.markets:
        return
    slug = rec.get("slug") or m.get("slug", "")
    ex.register_market(cid, tuple(ids), rules_of(slug))
    venue.markets[cid] = {"slug": slug, "tokens": list(ids), "outcomes": list(outs),
                          "end": m.get("endDate"), "start": m.get("eventStartTime")}
    for a, name in zip(ids, outs):
        venue.outcomes[a] = name
    for a in ids:
        venue.slug_of[a] = venue.markets[cid]["slug"]


__all__ = ["BotContext", "LocalBook", "PaperVenue", "VirtualClock", "replay_bots", "user_message"]

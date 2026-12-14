"""Run async bots against the paper exchange.

A bot is an object with any of these coroutine methods (and optionally a
plain ``accepts(ev) -> bool`` to skip market events it does not need):

    async def on_start(self, ctx)
    async def on_market_event(self, ctx, ev)     # BookSnapshot, LevelUpdate, TradePrint, ...
    async def on_user_event(self, ctx, msg)      # order and trade updates (user channel)
    async def on_stop(self, ctx)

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
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

from .api import (AcceptedOrder, CancelOrdersResponse, PaperClient, RejectedOrder, answer_from_reply,
                  open_order_view)
from .engine import SimExchange
from .events import BID, BookSnapshot, FeedEvent, LevelUpdate, PriceTick, WindowInfo
from .feed import parse_raw, read_records
from .prices import parse_price
from .orders import Order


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


@dataclass
class BotContext:
    bot_id: str
    venue: PaperVenue
    think_ms: int = 0  # added to every send: the bot's own compute time
    seen_ts: int = 0  # newest exchange ts received
    seen_recv: int = 0  # when it was received (exchange clock)
    books: dict[str, LocalBook] = field(default_factory=dict)
    prices: dict[str, PriceTick] = field(default_factory=dict)  # latest reference price per source
    windows: dict[str, WindowInfo] = field(default_factory=dict)  # slug -> latest official window numbers
    client: Any = None

    @property
    def markets(self) -> dict[str, dict]:
        return self.venue.markets

    def now_ms(self) -> int:
        return self.venue.now_ms()

    async def sleep(self, ms: float) -> None:
        await self.venue.sleep_ms(ms)

    def book(self, asset: str) -> LocalBook:
        return self.books.setdefault(asset, LocalBook())

    def log(self, table: str, **fields) -> None:
        """One telemetry row of the bot's own (features, decisions, ...),
        written next to the exchange's records with bot_id, ts and mode."""
        self.venue.ex._emit(table, bot_id=self.bot_id, ts=self.now_ms(), **fields)

    def _received(self, ev: FeedEvent) -> None:
        if isinstance(ev, PriceTick):  # another clock: not part of the exchange timeline
            self.prices[ev.source] = ev
            return
        if isinstance(ev, WindowInfo):
            self.windows[ev.asset] = ev
            return
        self.book(ev.asset).apply(ev)
        if ev.ts >= self.seen_ts:
            self.seen_ts = ev.ts
            self.seen_recv = self.venue.now_ms()


# ---------------------------------------------------------------- venue
class PaperVenue:
    """The paper exchange as the bots' client sees it: orders and cancels go
    out with a network leg each way; answers come back when decided."""

    def __init__(self, ex: SimExchange, clock: VirtualClock, sign_ms: int = 1, user_feed_delay_ms: int = 50) -> None:
        self.ex = ex
        self.clock = clock
        self.sign_ms = sign_ms  # SDK signing before the request leaves
        self.user_feed_delay_ms = user_feed_delay_ms
        self.markets: dict[str, dict] = {}
        self.outcomes: dict[str, str] = {}
        self.slug_of: dict[str, str] = {}  # token -> market slug
        self.bots: dict[str, tuple[Any, BotContext]] = {}
        self._ids = itertools.count(1)
        self._order_waiters: dict[str, asyncio.Future] = {}
        self._cancel_waiters: dict[str, tuple[asyncio.Future, dict, int]] = {}
        self._cancel_batches: dict[int, dict] = {}
        self._active = 0
        self.settle_timeout_s = 5.0
        self.errors: list[tuple[str, BaseException]] = []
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
                      settle_timeout_s: float = 5.0) -> SimExchange:
    """Replay archives with async bots on a virtual clock. Returns the exchange
    (telemetry in ``ex.sink``). A bot's exception is logged as ``bot_error``
    and, with ``raise_errors``, raised once the replay has finished.
    ``price_paths``: price recordings (``polysim-record-prices``), merged by
    receive time; bots get ``PriceTick`` events when they were received."""
    ex = ex or SimExchange(mode="replay")
    clock = VirtualClock()
    venue = PaperVenue(ex, clock)
    venue.settle_timeout_s = settle_timeout_s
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
        head, _, start = venue.slug_of.get(mk, "").rpartition("-")
        if not start.isdigit():
            return True
        length = 900 if head.endswith("15m") else 300 if head.endswith("5m") else None
        return length is None or (int(start) + length) * 1000 > ex.hist.watermark

    def emit_holes() -> None:
        for mk, a, b, kind in ex.hist.drain_new_holes():
            ex._emit("feed_gap", asset=mk, slug=venue.slug_of.get(mk, ""), start=a, end=b, ms=b - a, kind=kind)

    def deliver(ev: FeedEvent) -> Callable[[], None]:
        def fn():
            for bot, ctx in venue.bots.values():
                ctx._received(ev)
                if hasattr(bot, "on_market_event") and (not hasattr(bot, "accepts") or bot.accepts(ev)):
                    venue.spawn(bot.on_market_event(ctx, ev), ctx.bot_id)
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
                continue
            raw = rec.get("raw")
            if raw is None:
                continue
            n += 1
            recv_ms = ex.latency.local_ns_to_exch_ms(rec.get("recv_ns", 0))
            if "src" in rec:  # a reference price: to the bots only, when it was received
                for ev in parse_price(rec["src"], raw, rec.get("recv_ns", 0), n):
                    clock.call_at(recv_ms, deliver(ev))
                fed_until = recv_ms
                continue
            for ev in parse_raw(raw, rec.get("recv_ns", 0), n):
                ex.on_feed(ev, process=False)
                at = recv_ms if feed_delay_ms is None else ev.ts + feed_delay_ms
                clock.call_at(at, deliver(ev))
                if fed_exch is None or ev.ts > fed_exch:
                    fed_exch = ev.ts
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
    ex.register_market(cid, tuple(ids))
    venue.markets[cid] = {"slug": rec.get("slug") or m.get("slug", ""), "tokens": list(ids), "outcomes": list(outs),
                          "end": m.get("endDate"), "start": m.get("eventStartTime")}
    for a, name in zip(ids, outs):
        venue.outcomes[a] = name
    for a in ids:
        venue.slug_of[a] = venue.markets[cid]["slug"]


__all__ = ["BotContext", "LocalBook", "PaperVenue", "VirtualClock", "replay_bots", "user_message"]

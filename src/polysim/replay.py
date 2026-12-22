"""Replay recorded feed archives through the simulator with bots attached.

A bot here is any object with ``on_event(ctx, ev)``. It sees each event at
the host time it was received (``ev.recv_ns``), as it would live, and acts
through ``ctx``:

    class Bot:
        def on_event(self, ctx, ev):
            if ...:
                ctx.buy(asset, "0.52", "10", order_type="FAK", think_ms=2)

``ctx`` stamps every order with ``seen_ts`` (exchange time of the newest
event), the measured feed delay, and ``send_ts`` (receive time converted to
the exchange clock, plus the bot's thinking time), so the race report can
split where the time went.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .config import rules_of
from .engine import SimExchange, make_order
from .events import FeedEvent
from .feed import frame_data, is_frame, parse_data, read_records
from .orders import Order


@dataclass
class BotContext:
    ex: SimExchange
    bot_id: str
    seen_ts: int = 0  # newest exchange ts this bot has seen
    last_recv_ns: int = 0
    orders: list[Order] = field(default_factory=list)

    def _times(self, think_ms: float) -> tuple[int, int, int]:
        lat = self.ex.latency
        now_exch = lat.local_ns_to_exch_ms(self.last_recv_ns) if self.last_recv_ns else self.seen_ts
        feed_delay = max(0, now_exch - self.seen_ts)
        return self.seen_ts, feed_delay, now_exch + int(round(think_ms))

    def order(self, asset: str, side: str, price: str, size: str, *, order_type: str = "GTC",
              post_only: bool = False, expiration_s: int | None = None, think_ms: float = 0.0) -> Order:
        seen, delay, send = self._times(think_ms)
        o = make_order(self.bot_id, asset, side, price, size, order_type=order_type, post_only=post_only,
                       seen_ts=seen, send_ts=send, seen_feed_delay_ms=delay, expiration_s=expiration_s)
        self.ex.submit(o)
        self.orders.append(o)
        return o

    def buy(self, asset: str, price: str, size: str, **kw) -> Order:
        return self.order(asset, "BUY", price, size, **kw)

    def sell(self, asset: str, price: str, size: str, **kw) -> Order:
        return self.order(asset, "SELL", price, size, **kw)

    def cancel(self, order: Order, think_ms: float = 0.0) -> bool:
        _, _, send = self._times(think_ms)
        return self.ex.cancel(self.bot_id, order.order_id, send) == ""

    @property
    def account(self):
        return self.ex.account(self.bot_id)


def replay(paths: list[str] | list[Path], bots: dict[str, object] | None = None, ex: SimExchange | None = None,
           deposit: Decimal = Decimal("1000"), finish: bool = True) -> SimExchange:
    """Run archives through ``ex`` (a new SimExchange by default). Markets are
    registered from the recorder's ``market`` control lines."""
    ex = ex or SimExchange()
    bots = bots or {}
    ctxs = {bid: BotContext(ex, bid) for bid in bots}
    for bid in bots:
        ex.account(bid).deposit(deposit)
    n = 0
    for rec in read_records(paths):
        if rec.get("ctl") == "market":
            m = rec.get("market") or {}
            ids = m.get("clobTokenIds")
            ids = json.loads(ids) if isinstance(ids, str) else (ids or [])
            cid = m.get("conditionId") or rec.get("slug", "")
            if ids and cid not in ex.markets:
                ex.register_market(cid, tuple(ids), rules_of(rec.get("slug") or m.get("slug", "")))
            continue
        if not is_frame(rec):
            continue
        n += 1
        for ev in parse_data(frame_data(rec) or [], rec.get("recv_ns", 0), n):
            ex.on_feed(ev)
            _dispatch(bots, ctxs, ev)
    if finish:
        ex.process(ex.hist.watermark)  # resolve everything the feed covers
        ex.flush_reports()
    return ex


def _dispatch(bots: dict[str, object], ctxs: dict[str, BotContext], ev: FeedEvent) -> None:
    for bid, bot in bots.items():
        c = ctxs[bid]
        c.seen_ts = max(c.seen_ts, ev.ts)
        c.last_recv_ns = ev.recv_ns
        bot.on_event(c, ev)

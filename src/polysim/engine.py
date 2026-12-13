"""The simulated exchange.

Feed events go in through ``on_feed``; bot orders and cancels go in through
``submit`` and ``cancel``. Nothing is decided the moment a bot acts: an order
is only resolved once the real feed has moved ``resolve_guard_ms`` past the
exchange time at which the order would have been matched, so every competitor
action that happened before it is known. ``process`` does that work and is
called after every feed event (live) or as the replay clock advances.
"""

from __future__ import annotations

import heapq
import itertools
from dataclasses import dataclass, replace
from decimal import Decimal

from .book import BookHistory
from .config import BTC_UPDOWN, MarketRules, SimSettings
from .events import FeedEvent, MarketResolved, TickSizeChange
from .latency import LatencyModel
from .ledger import Account
from .maker import advance_level, join_queue
from .mirror import Canon
from .orders import Fill, Order
from .race import Depletion, RaceReport, build_race_report, finalize_race, plan_taker
from .telemetry import MemorySink, Sink
from .units import to_u

# Error strings follow the CLOB's wording where known; the full list is to be
# copied from https://docs.polymarket.com/resources/error-codes.md.
ERR_BALANCE = "not enough balance / allowance"
ERR_TICK = "invalid price: does not conform to the market tick size"
ERR_MIN_SIZE = "invalid order size: below the market minimum"
ERR_POST_ONLY = "invalid post-only order: order crosses book"
ERR_GTD = "invalid expiration: GTD orders must expire at least 3 minutes in the future"
ERR_HELD = "order is held in the taker delay and cannot be canceled"


@dataclass
class _Market:
    market_id: str
    assets: tuple[str, ...]
    rules: MarketRules
    resolved: bool = False


class SimExchange:
    def __init__(self, settings: SimSettings | None = None, latency: LatencyModel | None = None,
                 sink: Sink | None = None, mode: str = "paper") -> None:
        self.settings = settings or SimSettings()
        self.latency = latency or LatencyModel()
        self.sink = sink or MemorySink()
        self.mode = mode
        self.hist = BookHistory(self.settings.trade_attribution_window_ms)
        self.canon = Canon(enabled=self.settings.mirrored_books)
        self.hist.canon = self.canon
        self.depletion = Depletion(self.canon)
        self.accounts: dict[str, Account] = {}
        self.orders: dict[str, Order] = {}
        self.markets: dict[str, _Market] = {}
        self.asset_market: dict[str, _Market] = {}
        self.resting: dict[tuple[str, str, int], list[Order]] = {}
        self._queue: list[tuple[int, int, int, str]] = []  # (time, kind, seq, order_id)
        self._seq = itertools.count()
        self._ids = itertools.count(1)
        self._open_reports: list[tuple[Order, RaceReport]] = []
        self.reports: list[RaceReport] = []
        self.fills: list[Fill] = []

    # ------------------------------------------------------------ setup
    def register_market(self, market_id: str, assets: tuple[str, ...], rules: MarketRules = BTC_UPDOWN) -> None:
        m = _Market(market_id, assets, rules)
        self.markets[market_id] = m
        self.canon.register(assets)
        for a in assets:
            self.asset_market[a] = m

    def account(self, bot_id: str) -> Account:
        acc = self.accounts.get(bot_id)
        if acc is None:
            acc = Account(bot_id)
            self.accounts[bot_id] = acc
        return acc

    def rules_for(self, asset: str) -> MarketRules:
        m = self.asset_market.get(asset)
        return m.rules if m else BTC_UPDOWN

    def _emit(self, rtype: str, **fields) -> None:
        rec = {"type": rtype, "mode": self.mode}
        rec.update(fields)
        self.sink.write(rec)

    # ------------------------------------------------------------- feed
    def on_feed(self, ev: FeedEvent) -> None:
        self.hist.apply(ev)
        if isinstance(ev, TickSizeChange):
            m = self.asset_market.get(ev.asset)
            if m:
                m.rules = replace(m.rules, tick_u=ev.new_tick_u)
        self.process()
        if isinstance(ev, MarketResolved):
            self._settle(ev)

    # ----------------------------------------------------------- orders
    def submit(self, order: Order) -> Order:
        """Accept or reject at once (as the CLOB does for static checks), then
        queue the order for arrival at ``send_ts + network leg``.

        The caller sets ``seen_ts``, ``seen_feed_delay_ms`` and ``send_ts``
        (exchange clock; use ``latency.local_ns_to_exch_ms`` for local times).
        """
        if not order.order_id:
            order.order_id = f"sim-{next(self._ids)}"
        rules = self.rules_for(order.asset)
        acc = self.account(order.bot_id)
        reason = ""
        if order.price_u % rules.tick_u or not (rules.tick_u <= order.price_u <= 1_000_000 - rules.tick_u):
            reason = ERR_TICK
        elif order.size_u < rules.min_size_u:
            reason = ERR_MIN_SIZE
        elif order.order_type == "GTD" and (order.expiration_s is None or order.expiration_s * 1000 < order.send_ts + rules.gtd_min_ahead_s * 1000):
            reason = ERR_GTD
        elif not acc.can_reserve(order.side, order.asset, order.price_u, order.size_u):
            reason = ERR_BALANCE
        self.orders[order.order_id] = order
        if reason:
            order.status = "rejected"
            order.reject_reason = reason
            self._emit("order_rejected", order_id=order.order_id, bot_id=order.bot_id, reason=reason, send_ts=order.send_ts)
            return order
        acc.reserve(order.side, order.asset, order.price_u, order.size_u, order.order_id, order.send_ts)
        order.arrival_ts = order.send_ts + self.latency.sample_order_leg_ms()
        order.status = "pending"
        heapq.heappush(self._queue, (order.arrival_ts, 0, next(self._seq), order.order_id))
        self._emit("order_submitted", order=_order_dict(order))
        return order

    def cancel(self, bot_id: str, order_id: str, send_ts: int) -> bool:
        order = self.orders.get(order_id)
        if order is None or order.bot_id != bot_id or order.status in ("matched", "cancelled", "rejected", "expired"):
            return False
        if order.status == "held":
            self._emit("cancel_rejected", order_id=order_id, bot_id=bot_id, reason=ERR_HELD, send_ts=send_ts)
            return False
        order.cancel_sent_ts = send_ts
        order.cancel_arrival_ts = send_ts + self.latency.sample_order_leg_ms()
        heapq.heappush(self._queue, (order.cancel_arrival_ts, 2, next(self._seq), order_id))
        self._emit("cancel_submitted", order_id=order_id, bot_id=bot_id, send_ts=send_ts,
                   cancel_arrival_ts=order.cancel_arrival_ts)
        return True

    # ---------------------------------------------------------- process
    def process(self, watermark: int | None = None) -> None:
        """Resolve everything whose outcome is now known.

        ``watermark``: exchange time up to which the feed is complete. By
        default the latest exchange ts seen minus the resolve guard.
        """
        if watermark is None:
            watermark = self.hist.watermark - self.settings.resolve_guard_ms
        while self._queue and self._queue[0][0] <= watermark:
            t, kind, _, oid = heapq.heappop(self._queue)
            order = self.orders[oid]
            self._advance_makers(t)
            if kind == 0:
                self._on_arrival(order)
            elif kind == 1:
                self._on_match(order)
            elif kind == 2:
                self._on_cancel_arrival(order)
        self._advance_makers(watermark)
        self._expire_gtd(watermark)
        self._finalize_reports(watermark)

    def _virtual_makers(self, asset: str, book_side: str, price_u: int, t: int) -> list[Order]:
        out = []
        for o in self.resting.get(self.canon.key(asset, book_side, price_u), []):
            if o.status != "live" or o.remaining_u <= 0 or (o.rested_at is not None and o.rested_at > t):
                continue
            if o.cancel_arrival_ts is not None and o.cancel_arrival_ts <= t:
                continue
            out.append(o)
        return out

    def _on_arrival(self, order: Order) -> None:
        if order.status != "pending":
            return
        if order.cancel_arrival_ts is not None and order.cancel_arrival_ts <= order.arrival_ts:
            self._finish_cancel(order, order.arrival_ts)
            return
        plan, _, stp = plan_taker(self.hist, order, self.depletion,
                                  self._virtual_makers if self.settings.bot_crossing else None, order.arrival_ts)
        marketable = bool(plan) or stp
        rules = self.rules_for(order.asset)
        if marketable and order.post_only:
            self._reject_late(order, ERR_POST_ONLY)
            return
        if marketable:
            order.match_ts = order.arrival_ts + rules.taker_delay_ms + self.settings.engine_processing_ms
            if order.match_ts > order.arrival_ts:
                order.status = "held"
                self._emit("order_held", order_id=order.order_id, bot_id=order.bot_id,
                           arrival_ts=order.arrival_ts, match_ts=order.match_ts)
                heapq.heappush(self._queue, (order.match_ts, 1, next(self._seq), order.order_id))
            else:
                self._on_match(order)
            return
        if order.order_type in ("FOK", "FAK"):
            order.match_ts = order.arrival_ts
            report = build_race_report(self.hist, order, self.depletion, [], self.settings.race_curve_offsets_ms)
            self._record_report(order, report)
            self._kill(order, order.arrival_ts, "no liquidity at the limit price on arrival")
            return
        self._rest(order, order.arrival_ts)

    def _on_match(self, order: Order) -> None:
        if order.status not in ("held", "pending"):
            return
        m = order.match_ts
        acc = self.account(order.bot_id)
        plan, stp_left, stp = plan_taker(self.hist, order, self.depletion,
                                         self._virtual_makers if self.settings.bot_crossing else None, m)
        total = sum(p.size_u for p in plan)
        if order.order_type == "FOK" and total < order.remaining_u:
            report = build_race_report(self.hist, order, self.depletion, [], self.settings.race_curve_offsets_ms, stp_left)
            report.outcome = "LOST" if report.outcome != "NOTHING_SEEN" else report.outcome
            self._record_report(order, report)
            self._kill(order, m, "FOK could not be filled in full at match time")
            return
        report = build_race_report(self.hist, order, self.depletion, plan, self.settings.race_curve_offsets_ms, stp_left)
        self._record_report(order, report)
        rules = self.rules_for(order.asset)
        for p in plan:
            fill = Fill(trade_id=f"t-{next(self._ids)}", order_id=order.order_id, bot_id=order.bot_id,
                        asset=order.asset, side=order.side, liquidity="taker", price_u=p.price_u,
                        size_u=p.size_u, ts=m, source=p.source,
                        counterparty_bot=p.maker_order.bot_id if p.maker_order else None,
                        counterparty_order=p.maker_order.order_id if p.maker_order else None)
            order.filled_u += p.size_u
            acc.apply_fill(fill, order.price_u, rules.fee, self.settings.fee_in_pusd)
            self._record_fill(fill)
            if p.source == "real":
                self.depletion.add(order.asset, order.book_side_taken, p.price_u, m, p.size_u, order.bot_id, order.order_id)
            elif p.maker_order is not None:
                self._fill_maker(p.maker_order, p.size_u, m, cause="bot", counter=order)
        if order.remaining_u <= 0:
            order.status = "matched"
            self._emit("order_done", order_id=order.order_id, bot_id=order.bot_id, status="matched", ts=m)
        elif stp or order.order_type in ("FAK", "FOK"):
            self._kill(order, m, "self-trade prevented" if stp else "FAK remainder cancelled")
        else:
            self._rest(order, m)

    def _rest(self, order: Order, t: int) -> None:
        order.status = "live"
        key = self.canon.key(order.asset, order.book_side_rests, order.price_u)
        join_queue(self.hist, order, t, key)
        self.resting.setdefault(key, []).append(order)
        self._emit("order_live", order_id=order.order_id, bot_id=order.bot_id, ts=t,
                   queue_ahead_u=order.queue_ahead_u, price_u=order.price_u, side=order.side)

    def _advance_makers(self, until: int) -> None:
        for key, lst in self.resting.items():
            live = [o for o in lst if o.status == "live"]
            if len(live) != len(lst):
                self.resting[key] = live
            for ev in advance_level(self.hist, key, live, until, self.settings.queue_model):
                self._book_maker_fill(ev.order, ev.size_u, ev.ts, ev.cause, ev.queue_ahead_before_u)

    def _fill_maker(self, o: Order, size_u: int, ts: int, cause: str, counter: Order | None = None) -> None:
        o.filled_u += size_u
        self._book_maker_fill(o, size_u, ts, cause, o.queue_ahead_u, counter)

    def _book_maker_fill(self, o: Order, size_u: int, ts: int, cause: str, ahead_before: int,
                         counter: Order | None = None) -> None:
        rules = self.rules_for(o.asset)
        fill = Fill(trade_id=f"t-{next(self._ids)}", order_id=o.order_id, bot_id=o.bot_id, asset=o.asset,
                    side=o.side, liquidity="maker", price_u=o.price_u, size_u=size_u, ts=ts,
                    source="bot" if counter else "real",
                    counterparty_bot=counter.bot_id if counter else None,
                    counterparty_order=counter.order_id if counter else None,
                    extra={"cause": cause, "queue_ahead_before_u": ahead_before,
                           "rested_at": o.rested_at, "ms_resting": ts - (o.rested_at or ts)})
        self.account(o.bot_id).apply_fill(fill, o.price_u, rules.fee, self.settings.fee_in_pusd)
        self._record_fill(fill)
        if o.remaining_u <= 0:
            o.status = "matched"
            self._emit("order_done", order_id=o.order_id, bot_id=o.bot_id, status="matched", ts=ts)

    def _on_cancel_arrival(self, order: Order) -> None:
        if order.status == "live":
            self._advance_makers(order.cancel_arrival_ts)
            if order.status == "live":
                self._finish_cancel(order, order.cancel_arrival_ts)
        elif order.status == "held":
            self._emit("cancel_rejected", order_id=order.order_id, bot_id=order.bot_id, reason=ERR_HELD,
                       send_ts=order.cancel_sent_ts)
            order.cancel_arrival_ts = None

    def _finish_cancel(self, order: Order, t: int) -> None:
        self.account(order.bot_id).release(order.side, order.asset, order.price_u, order.remaining_u, order.order_id, t)
        picked = order.filled_u
        order.status = "cancelled"
        self._emit("order_done", order_id=order.order_id, bot_id=order.bot_id, status="cancelled", ts=t,
                   cancel_sent_ts=order.cancel_sent_ts, filled_before_cancel_u=picked)

    def _kill(self, order: Order, t: int, why: str) -> None:
        self.account(order.bot_id).release(order.side, order.asset, order.price_u, order.remaining_u, order.order_id, t)
        order.status = "matched" if order.filled_u else "cancelled"
        self._emit("order_done", order_id=order.order_id, bot_id=order.bot_id, status=order.status, ts=t, note=why)

    def _reject_late(self, order: Order, reason: str) -> None:
        self.account(order.bot_id).release(order.side, order.asset, order.price_u, order.remaining_u, order.order_id, order.arrival_ts)
        order.status = "rejected"
        order.reject_reason = reason
        self._emit("order_rejected", order_id=order.order_id, bot_id=order.bot_id, reason=reason, send_ts=order.send_ts,
                   arrival_ts=order.arrival_ts)

    def _expire_gtd(self, watermark: int) -> None:
        for lst in self.resting.values():
            for o in lst:
                if o.status == "live" and o.order_type == "GTD" and o.expiration_s is not None:
                    eff = (o.expiration_s - self.rules_for(o.asset).gtd_early_expiry_s) * 1000
                    if eff <= watermark:
                        self.account(o.bot_id).release(o.side, o.asset, o.price_u, o.remaining_u, o.order_id, eff)
                        o.status = "expired"
                        self._emit("order_done", order_id=o.order_id, bot_id=o.bot_id, status="expired", ts=eff)

    # -------------------------------------------------------- telemetry
    def _record_fill(self, fill: Fill) -> None:
        self.fills.append(fill)
        self._emit("fill", **fill.__dict__)

    def _record_report(self, order: Order, report: RaceReport) -> None:
        self.reports.append(report)
        self._open_reports.append((order, report))

    def _finalize_reports(self, watermark: int) -> None:
        keep = []
        for order, rep in self._open_reports:
            if rep.match_ts + self.settings.race_slack_horizon_ms <= watermark:
                finalize_race(self.hist, order, self.depletion, rep, self.settings.race_curve_offsets_ms,
                              self.settings.race_slack_horizon_ms)
                self._emit("race", **rep.to_dict())
            else:
                keep.append((order, rep))
        self._open_reports = keep

    def flush_reports(self) -> None:
        """Emit reports that are still waiting for their slack horizon (end of run)."""
        for order, rep in self._open_reports:
            finalize_race(self.hist, order, self.depletion, rep, self.settings.race_curve_offsets_ms,
                          max(0, min(self.settings.race_slack_horizon_ms, self.hist.watermark - rep.match_ts)))
            rep.slack_final = False
            self._emit("race", **rep.to_dict())
        self._open_reports = []

    # ------------------------------------------------------- settlement
    def _settle(self, ev: MarketResolved) -> None:
        m = self.asset_market.get(ev.winning_asset) or self.asset_market.get(ev.asset)
        if m is None or m.resolved:
            return
        m.resolved = True
        for acc in self.accounts.values():
            for a in m.assets:
                paid = acc.settle(a, Decimal(1) if a == ev.winning_asset else Decimal(0), ev.ts)
                if acc.positions_u.get(a) is not None:
                    self._emit("settlement", bot_id=acc.bot_id, market=m.market_id, asset=a,
                               winner=(a == ev.winning_asset), payout=paid, ts=ev.ts)


def _order_dict(o: Order) -> dict:
    d = dict(o.__dict__)
    d.pop("processed_until", None)
    return d


def make_order(bot_id: str, asset: str, side: str, price: str, size: str, *, order_type: str = "GTC",
               post_only: bool = False, seen_ts: int = 0, send_ts: int = 0, seen_feed_delay_ms: int = 0,
               expiration_s: int | None = None) -> Order:
    return Order(order_id="", bot_id=bot_id, asset=asset, side=side, price_u=to_u(price), size_u=to_u(size),
                 order_type=order_type, post_only=post_only, seen_ts=seen_ts, send_ts=send_ts,
                 seen_feed_delay_ms=seen_feed_delay_ms, expiration_s=expiration_s)

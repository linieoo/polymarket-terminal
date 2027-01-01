"""The simulated exchange.

Feed events go in through ``on_feed``; bot orders and cancels go in through
``submit`` and ``cancel``. Nothing is decided the moment a bot acts: an order
is only resolved once its market's feed has moved ``resolve_guard_ms`` past
the exchange time at which the order would have been matched, so every
competitor action that happened before it is known. ``process`` does that
work and is called after every feed event (live) or as the replay clock
advances.

Every order gets exactly one ``order_reply`` record: the answer POST /order
would give, with the exchange time it was decided (``ts``). Listeners
registered with ``listen`` see every record as it is emitted.

NEX rules (docs: nex/trading-reference, checked 2026-12-14):
- an incoming order that trades and leaves less than the minimum size has
  that remainder canceled (status matched);
- a resting order whose remainder falls below 0.01 shares is canceled;
- reaching your own resting order cancels the rest of the incoming order;
- FOK/FAK that cannot match on arrival are rejected with the CLOB wording;
  a held FOK that cannot fill in full at release, or a held FAK that finds
  nothing, is canceled (reply status "canceled");
- held orders cannot be canceled; a GTD that expires while held, or a market
  cleared while the order is held, rejects it with the documented reason.
"""

from __future__ import annotations

import heapq
import itertools
from collections import Counter, deque
from dataclasses import dataclass, field, replace
from decimal import Decimal

from .book import BookHistory
from .config import BTC_UPDOWN, MarketRules, SimSettings
from .events import BookSnapshot, FeedEvent, LevelUpdate, MarketResolved, TickSizeChange, TradePrint
from .latency import LatencyModel
from .ledger import Account
from .maker import advance_level, join_queue
from .mirror import Canon
from .orders import BUY, Fill, Order
from .race import Depletion, RaceReport, build_race_report, finalize_race, plan_fills_all, plan_taker
from .telemetry import MemorySink, Sink
from .units import MICRO, from_u, notional, to_u

# Wording from docs resources/error-codes and nex/trading-reference (checked
# 2026-12-14). Bots should match a stable prefix, as the docs advise.
ERR_BALANCE = "not enough balance / allowance"
ERR_POST_ONLY = "invalid post-only order: order crosses book"
ERR_GTD = "invalid expiration"
ERR_FOK = "order couldn't be fully filled. FOK orders are fully filled or killed."
ERR_FAK = ("no orders found to match with FAK order. "
           "FAK orders are partially filled or killed if no match is found.")
ERR_EXPIRED_HELD = "order expired while held for the market's taker delay"
ERR_CLEARED_HELD = "market was cleared while the order was held"
ERR_OPEN_LIMIT = "open order limit reached"
# docs trading/matching-engine (checked 2026-12-31): HTTP 503 while trading has stopped
ERR_STOPPED = "Trading is currently cancel-only. New orders are not accepted, but cancels are allowed."
# Not documented; our own wording.
ERR_HELD = "order is held for the market's taker delay and cannot be canceled"
ERR_MARKET_CLOSED = "market is closed"
ERR_NOT_FOUND = "order not found"
ERR_DONE = "order is already matched, canceled or expired"
# Replay only, never sent by the exchange: the recording misses this market's
# messages at the order's arrival, so the paper exchange cannot tell what it
# would have met. Counted apart in reports.
ERR_FEED_GAP = "sim: no recorded market data at arrival (feed gap); order not simulated"

MIN_REST_U = 10_000  # a resting remainder under 0.01 shares is canceled
CENT = 10_000  # the usual price step, 0.01


def _dec(u: int) -> str:
    return format(from_u(u).normalize(), "f")


def err_tick(order_id: str, price_u: int, tick_u: int) -> str:
    return f"order {order_id} is invalid. Price ({_dec(price_u)}) breaks minimum tick size rule: {_dec(tick_u)}"


def err_min_size(order_id: str, size_u: int, min_u: int) -> str:
    return f"order {order_id} is invalid. Size ({_dec(size_u)}) lower than the minimum: {_dec(min_u)}"


def err_balance(balance_u: int, required_u: int) -> str:
    # Amounts in base units (6 decimals); "required amount" includes open orders.
    return f"{ERR_BALANCE}: the balance is not enough -> balance: {balance_u}, required amount: {required_u}"


@dataclass
class _Market:
    market_id: str
    assets: tuple[str, ...]
    rules: MarketRules
    resolved: bool = False
    resolved_ts: int | None = None  # exchange ms of the resolution
    forgotten: bool = False  # its book history was dropped (long after resolution)
    close_ts: int | None = None  # exchange ms after which no orders are accepted
    tick_changes: list = field(default_factory=list)  # [(ts, tick_u)] from tick_size_change

    def rules_at(self, t: int) -> MarketRules:
        tick = None
        for ts, tk in self.tick_changes:
            if ts <= t:
                tick = tk
        return self.rules if tick is None else replace(self.rules, tick_u=tick)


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
        self.depletion = Depletion(self.canon, per_bot=self.settings.isolated_bots)
        self.accounts: dict[str, Account] = {}
        self.orders: dict[str, Order] = {}
        self.markets: dict[str, _Market] = {}
        self.asset_market: dict[str, _Market] = {}
        self.resting: dict[tuple[str, str, int], list[Order]] = {}
        # One queue per market with something pending: (time, kind, seq, order_id); kind 0 arrival,
        # 1 match, 2 cancel. Empty ones are dropped: ``process`` walks them all, up to 100 times a second.
        self._queues: dict[str, list[tuple[int, int, int, str]]] = {}
        self._seq = itertools.count()
        self._ids = itertools.count(1)
        self._open_reports: list[tuple[Order, RaceReport]] = []
        self._listeners: list = []
        self._pending_settle: list[MarketResolved] = []
        self._pruned_at = 0
        self.reports: deque[RaceReport] = deque(maxlen=1000)  # the latest; all of them are in the telemetry
        self.fills: list[Fill] = []  # long runs keep the last ten minutes or so (see _maybe_prune)
        self.fill_counts: Counter[str] = Counter()  # bot -> fills since the start
        self.last_trade: int | None = None  # exchange ms of the newest trade in any market (kept with ``halt_ms``)
        self.halts: list[tuple[int, int]] = []  # times without one for ``halt_ms`` or longer

    # ------------------------------------------------------------ setup
    def register_market(self, market_id: str, assets: tuple[str, ...], rules: MarketRules = BTC_UPDOWN,
                        close_ts: int | None = None) -> None:
        m = _Market(market_id, assets, rules, close_ts=close_ts)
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

    def rules_for(self, asset: str, t: int | None = None) -> MarketRules:
        """The market's rules, with the tick size in force at exchange time
        ``t`` (the latest known when ``t`` is None)."""
        m = self.asset_market.get(asset)
        if m is None:
            return BTC_UPDOWN
        return m.rules_at(t if t is not None else 1 << 62)

    def listen(self, fn) -> None:
        """Call ``fn(record)`` for every telemetry record (fills, replies, ...)."""
        self._listeners.append(fn)

    def _emit(self, rtype: str, **fields) -> None:
        rec = {"type": rtype, "mode": self.mode}
        rec.update(fields)
        self.sink.write(rec)
        for fn in self._listeners:
            fn(rec)

    def _mkey(self, asset: str) -> str:
        m = self.asset_market.get(asset)
        return m.market_id if m else asset

    def _push(self, order: Order, t: int, kind: int) -> None:
        heapq.heappush(self._queues.setdefault(self._mkey(order.asset), []), (t, kind, next(self._seq), order.order_id))

    def next_queue_time(self) -> int | None:
        """Earliest pending arrival, match or cancel on any market."""
        heads = [q[0][0] for q in self._queues.values() if q]
        return min(heads) if heads else None

    def open_orders(self, bot_id: str) -> list[Order]:
        return [o for o in self.orders.values()
                if o.bot_id == bot_id and o.status in ("pending", "held", "live")]

    # ------------------------------------------------------------- feed
    def on_feed(self, ev: FeedEvent, process: bool = True) -> None:
        """Add a feed event. Live, every event also resolves what it can
        (``process``). A replay that feeds ahead of its bots' clock passes
        ``process=False`` and calls ``process(watermark=now)`` itself."""
        self.hist.apply(ev)
        if isinstance(ev, LevelUpdate):
            if ev.price_u % CENT and ev.size_u:
                self._seen_finer(ev)
        elif isinstance(ev, BookSnapshot):
            self._step_of_book(ev)
        elif isinstance(ev, TickSizeChange):
            m = self.asset_market.get(ev.asset)
            if m:
                m.tick_changes.append((ev.ts, ev.new_tick_u))
                m.tick_changes.sort()
        elif isinstance(ev, MarketResolved):
            self._pending_settle.append(ev)
        elif isinstance(ev, TradePrint) and self.settings.halt_ms:
            self._traded(ev.ts)
        if process:
            self.process()

    def _traded(self, ts: int) -> None:
        last = self.last_trade
        if last is not None and ts - last >= self.settings.halt_ms:
            self.halts.append((last, ts))
            self._emit("halt", start=last, end=ts, ms=ts - last)
        if last is None or ts > last:
            self.last_trade = ts

    def halted(self, t: int) -> bool:
        """Nobody could trade at exchange time ``t``: no trade in any market for ``halt_ms`` around it."""
        if self.last_trade is None:
            return False
        if t > self.last_trade:
            return self.hist.watermark - self.last_trade >= self.settings.halt_ms
        return any(a < t < b for a, b in self.halts)

    def _step_of_book(self, ev: BookSnapshot) -> None:
        """A full book that names the market's price step, or shows prices between whole cents."""
        m = self.asset_market.get(ev.asset)
        if m is None:
            return
        if not ev.tick_u:
            if not m.tick_changes and any(p % CENT for p, _ in ev.bids + ev.asks):
                self._seen_finer(ev)
        elif m.rules_at(ev.ts).tick_u != ev.tick_u and (not m.tick_changes or m.tick_changes[-1][0] < ev.ts):
            m.tick_changes.append((ev.ts, ev.tick_u))

    def _seen_finer(self, ev: FeedEvent) -> None:
        """A price between whole cents in a market nobody said is on a finer step (it started on it, or the message was
        missed): 0.001 from now on. What the exchange says always wins."""
        m = self.asset_market.get(ev.asset)
        if m is not None and not m.tick_changes and m.rules.tick_u == CENT:
            m.tick_changes.append((ev.ts, CENT // 10))

    # ----------------------------------------------------------- orders
    def submit(self, order: Order) -> Order:
        """Queue the order for arrival at ``send_ts + network leg``; static
        checks are answered as of arrival, like the exchange does.

        The caller sets ``seen_ts``, ``seen_feed_delay_ms`` and ``send_ts``
        (exchange clock; use ``latency.local_ns_to_exch_ms`` for local times).
        """
        if not order.order_id:
            order.order_id = f"sim-{next(self._ids)}"
        acc = self.account(order.bot_id)
        order.arrival_ts = order.send_ts + self.latency.sample_order_leg_ms()
        rules = self.rules_for(order.asset, order.arrival_ts)
        m = self.asset_market.get(order.asset)
        if m is not None and not order.market:
            order.market = m.market_id
        reason = ""
        if m is not None and (m.resolved or (m.close_ts is not None and order.arrival_ts >= m.close_ts)):
            reason = ERR_MARKET_CLOSED
        elif order.price_u % rules.tick_u or not (rules.tick_u <= order.price_u <= MICRO - rules.tick_u):
            reason = err_tick(order.order_id, order.price_u, rules.tick_u)
        elif order.amount_u is None and order.size_u < rules.min_size_u:
            reason = err_min_size(order.order_id, order.size_u, rules.min_size_u)
        elif order.order_type == "GTD" and (order.expiration_s is None or order.expiration_s * 1000 < order.send_ts + rules.gtd_min_ahead_s * 1000):
            reason = ERR_GTD
        elif self.settings.open_order_limit is not None and len(self.open_orders(order.bot_id)) >= self.settings.open_order_limit:
            reason = ERR_OPEN_LIMIT
        elif self.settings.reject_in_feed_holes and self.hist.in_hole(order.asset, order.arrival_ts):
            reason = ERR_FEED_GAP
        else:
            reason = self._balance_error(acc, order)
        self.orders[order.order_id] = order
        if reason:
            order.status = "rejected"
            order.reject_reason = reason
            self._emit("order_rejected", order_id=order.order_id, bot_id=order.bot_id, reason=reason,
                       send_ts=order.send_ts, arrival_ts=order.arrival_ts)
            self._reply(order, order.arrival_ts, error=reason)
            return order
        if order.amount_u is not None:
            acc.reserve(BUY, order.asset, MICRO, order.amount_u, order.order_id, order.send_ts)
        else:
            acc.reserve(order.side, order.asset, order.price_u, order.size_u, order.order_id, order.send_ts)
        order.status = "pending"
        self._push(order, order.arrival_ts, 0)
        self._emit("order_submitted", order=_order_dict(order))
        return order

    def _balance_error(self, acc: Account, order: Order) -> str:
        if order.side == BUY:
            need = from_u(order.amount_u) if order.amount_u is not None else notional(order.price_u, order.size_u)
            if acc.free_cash >= need:
                return ""
            return err_balance(int(acc.cash * MICRO), int((acc.reserved_cash + need) * MICRO))
        if acc.free_shares_u(order.asset) >= order.size_u:
            return ""
        return err_balance(acc.positions_u.get(order.asset, 0),
                           acc.reserved_shares_u.get(order.asset, 0) + order.size_u)

    def cancel(self, bot_id: str, order_id: str, send_ts: int, leg_ms: int | None = None) -> str:
        """Send a cancel. Returns "" if it was sent, else the reason it is
        refused at once (unknown order, already done, held). The outcome of
        a sent cancel is a ``cancel_reply`` record at its arrival."""
        order = self.orders.get(order_id)
        if order is None or order.bot_id != bot_id:
            return ERR_NOT_FOUND
        if order.status in ("matched", "cancelled", "rejected", "expired", "invalid"):
            return ERR_DONE
        if order.status == "held":
            self._emit("cancel_rejected", order_id=order_id, bot_id=bot_id, reason=ERR_HELD, send_ts=send_ts)
            return ERR_HELD
        order.cancel_sent_ts = send_ts
        order.cancel_arrival_ts = send_ts + (leg_ms if leg_ms is not None else self.latency.sample_order_leg_ms())
        self._push(order, order.cancel_arrival_ts, 2)
        self._emit("cancel_submitted", order_id=order_id, bot_id=bot_id, send_ts=send_ts,
                   cancel_arrival_ts=order.cancel_arrival_ts)
        return ""

    # ---------------------------------------------------------- process
    def ready_until(self, mkey: str) -> int:
        """Exchange time up to which this market's outcome is known."""
        m, st = self.markets.get(mkey), self.settings
        asset = m.assets[0] if m else mkey
        ready = max(self.hist.market_watermark(asset) - st.resolve_guard_ms, self.hist.watermark - st.quiet_market_guard_ms)
        if st.halt_ms and self.last_trade is not None and st.halt_soon_ms < self.hist.watermark - self.last_trade < st.halt_ms:
            return min(ready, self.last_trade + st.halt_soon_ms)
        return ready

    def process(self, watermark: int | None = None) -> None:
        """Resolve everything whose outcome is now known.

        ``watermark``: exchange time up to which the feed is complete (all
        markets). By default each market's own newest timestamp minus the
        resolve guard.
        """
        mkeys = set(self._queues) | {self._mkey(k[0]) for k in self.resting}
        for mkey in mkeys:
            ready = watermark if watermark is not None else self.ready_until(mkey)
            self._process_market(mkey, ready)
        if self._pending_settle:
            keep = []
            for ev in self._pending_settle:
                mkey = self._mkey(ev.asset)
                if watermark is None or ev.ts <= watermark:
                    # Nothing comes after a resolution: settle what came before it, then pay.
                    self._process_market(mkey, ev.ts)
                    self._settle(ev)
                else:
                    keep.append(ev)
            self._pending_settle = keep
        self._finalize_reports(watermark)
        self._maybe_prune(watermark if watermark is not None else self.hist.watermark)

    def _maybe_prune(self, now: int) -> None:
        """Keep memory flat on long runs: drop book history nobody can ask
        about any more (older than ``history_keep_ms`` and than every open
        order's or race report's start)."""
        keep = self.settings.history_keep_ms
        if keep is None or now - self._pruned_at < keep // 4:
            return
        self._pruned_at = now
        before = now - keep
        for o in self.orders.values():
            if o.status in ("pending", "held"):
                before = min(before, o.seen_ts - 1000)
            elif o.status == "live":
                before = min(before, o.processed_until[0] - 1000)
        for o, rep in self._open_reports:
            before = min(before, rep.seen_ts - 1000, rep.match_ts - 1000)
        self.depletion.prune(self.hist, before)
        self.hist.prune(before)
        # Finished orders stay findable for ten minutes, then go (a market maker
        # posts thousands an hour; live paper runs for days).
        done_before = now - max(keep, 600_000)
        reported = {id(o) for o, _ in self._open_reports}
        for oid in [oid for oid, o in self.orders.items()
                    if o.status in ("matched", "cancelled", "rejected", "expired", "invalid")
                    and max(o.seen_ts, o.arrival_ts) < done_before and id(o) not in reported]:
            del self.orders[oid]
        n = next((i for i, f in enumerate(self.fills) if f.ts >= done_before), len(self.fills))
        if n:
            del self.fills[:n]
        # Markets resolved over ten minutes ago: their book history goes too
        # (a 5m/15m run adds ~16 markets an hour).
        for m in self.markets.values():
            if m.resolved and not m.forgotten and m.resolved_ts is not None and m.resolved_ts < done_before:
                if any(o.status in ("pending", "held", "live") and o.asset in m.assets for o in self.orders.values()):
                    continue
                self.hist.forget_assets(m.assets)
                for key in [k for k, lst in self.resting.items() if k[0] in m.assets and not lst]:
                    del self.resting[key]
                m.forgotten = True

    def _process_market(self, mkey: str, ready: int) -> None:
        q = self._queues.get(mkey, [])
        while q and q[0][0] <= ready:
            t, kind, _, oid = heapq.heappop(q)
            order = self.orders[oid]
            self._advance_makers(t, mkey)
            if kind == 0:
                self._on_arrival(order)
            elif kind == 1:
                self._on_match(order)
            elif kind == 2:
                self._on_cancel_arrival(order)
        if not q:
            self._queues.pop(mkey, None)
        self._advance_makers(ready, mkey)
        self._expire_gtd(ready, mkey)

    def _virtual_makers(self, asset: str, book_side: str, price_u: int, t: int) -> list[Order]:
        out = []
        for o in self.resting.get(self.canon.key(asset, book_side, price_u), []):
            if o.status != "live" or o.remaining_u <= 0 or (o.rested_at is not None and o.rested_at > t):
                continue
            if o.cancel_arrival_ts is not None and o.cancel_arrival_ts <= t:
                continue
            out.append(o)
        return out

    def _depl(self, order: Order):
        """The liquidity this order's bot has already taken (all bots' unless isolated)."""
        return self.depletion.view(order.bot_id) if self.settings.isolated_bots else self.depletion

    def _makers_for(self, order: Order):
        """Paper orders an incoming order can meet: all bots', only its own bot's
        (for self-trade prevention) when bots are isolated, or none."""
        if self.settings.isolated_bots:
            return lambda a, s, p, t: [o for o in self._virtual_makers(a, s, p, t) if o.bot_id == order.bot_id]
        return self._virtual_makers if self.settings.bot_crossing else None

    def _closed_at(self, order: Order, t: int) -> bool:
        m = self.asset_market.get(order.asset)
        return m is not None and (m.resolved or (m.close_ts is not None and t >= m.close_ts))

    def _on_arrival(self, order: Order) -> None:
        if order.status != "pending":
            return
        t = order.arrival_ts
        if self._closed_at(order, t):
            self._reject_late(order, ERR_MARKET_CLOSED, t)
            return
        if self.halted(t):
            self._reject_late(order, ERR_STOPPED, t)
            return
        plan, _, stp = plan_taker(self.hist, order, self._depl(order), self._makers_for(order), t)
        marketable = bool(plan) or stp
        rules = self.rules_for(order.asset)
        if marketable and order.post_only:
            self._reject_late(order, ERR_POST_ONLY, t)
            return
        kill_reason = ""
        if order.order_type == "FOK" and not plan_fills_all(order, plan):
            kill_reason = ERR_FOK
        elif order.order_type == "FAK" and not plan:
            kill_reason = ERR_FAK
        if kill_reason:
            order.match_ts = t
            report = build_race_report(self.hist, order, self._depl(order), [], self.settings.race_curve_offsets_ms)
            self._record_report(order, report)
            self._reject_late(order, kill_reason, t)
            return
        if marketable:
            order.match_ts = t + rules.taker_delay_at(t) + self.settings.engine_processing_ms
            if order.match_ts > t:
                order.status = "held"
                self._emit("order_held", order_id=order.order_id, bot_id=order.bot_id,
                           arrival_ts=t, match_ts=order.match_ts)
                self._push(order, order.match_ts, 1)
            else:
                self._on_match(order)
            return
        self._rest(order, t)
        self._reply(order, t, status="live")

    def _on_match(self, order: Order) -> None:
        if order.status not in ("held", "pending"):
            return
        m = order.match_ts
        if self._closed_at(order, m):
            self._reject_late(order, ERR_CLEARED_HELD, m)
            return
        if self.halted(m):
            self._reject_late(order, ERR_STOPPED, m)
            return
        if order.order_type == "GTD" and order.expiration_s is not None and \
                (order.expiration_s - self.rules_for(order.asset).gtd_early_expiry_s) * 1000 <= m:
            self._reject_late(order, ERR_EXPIRED_HELD, m)
            return
        acc = self.account(order.bot_id)
        plan, stp_left, stp = plan_taker(self.hist, order, self._depl(order), self._makers_for(order), m)
        if order.order_type == "FOK" and not plan_fills_all(order, plan):
            report = build_race_report(self.hist, order, self._depl(order), [], self.settings.race_curve_offsets_ms, stp_left)
            report.outcome = "LOST" if report.outcome != "NOTHING_SEEN" else report.outcome
            self._record_report(order, report)
            self._kill(order, m, "FOK could not be filled in full at release")
            return
        report = build_race_report(self.hist, order, self._depl(order), plan, self.settings.race_curve_offsets_ms, stp_left)
        self._record_report(order, report)
        rules = self.rules_for(order.asset)
        trade_id = f"t-{next(self._ids)}" if plan else ""  # one settlement group per match (NEX)
        if trade_id:
            order.trade_ids.append(trade_id)
        for i, p in enumerate(plan):
            fill = Fill(trade_id=trade_id, order_id=order.order_id, bot_id=order.bot_id,
                        asset=order.asset, side=order.side, liquidity="taker", price_u=p.price_u,
                        size_u=p.size_u, ts=m, source=p.source,
                        counterparty_bot=p.maker_order.bot_id if p.maker_order else None,
                        counterparty_order=p.maker_order.order_id if p.maker_order else None,
                        extra={"fill_no": i})
            order.filled_u += p.size_u
            order.spent_u += -(-p.size_u * p.price_u // MICRO) if order.side == BUY else p.size_u * p.price_u // MICRO
            order.fill_cost += notional(p.price_u, p.size_u)
            # A spend order reserved its budget at 1.0 per unit: release what this fill cost.
            acc.apply_fill(fill, p.price_u if order.amount_u is not None else order.price_u,
                           rules.fee, self.settings.fee_in_pusd)
            self._record_fill(fill)
            if p.source == "real":
                self.depletion.add(order.asset, order.book_side_taken, p.price_u, m, p.size_u, order.bot_id, order.order_id)
            elif p.maker_order is not None:
                self._fill_maker(p.maker_order, p.size_u, m, cause="bot", counter=order)
        if self._complete(order):
            order.status = "matched"
            self._release_rest(order, m)
            self._emit("order_done", order_id=order.order_id, bot_id=order.bot_id, status="matched", ts=m)
            self._reply(order, m, status="matched")
        elif stp or order.order_type in ("FAK", "FOK") or order.amount_u is not None:
            self._kill(order, m, "self-trade prevented" if stp else "FAK remainder cancelled")
        elif order.filled_u and order.remaining_u < rules.min_size_u:
            self._kill(order, m, "remainder below the minimum size cancelled")
        else:
            self._rest(order, m)
            self._reply(order, m, status="live")

    def _complete(self, order: Order) -> bool:
        if order.amount_u is not None:
            return order.budget_left_u < 10_000 or order.filled_u > 0 and \
                order.budget_left_u * MICRO // order.price_u == 0
        return order.remaining_u <= 0

    def _rest(self, order: Order, t: int) -> None:
        order.status = "live"
        key = self.canon.key(order.asset, order.book_side_rests, order.price_u)
        join_queue(self.hist, order, t, key)
        self.resting.setdefault(key, []).append(order)
        self._emit("order_live", order_id=order.order_id, bot_id=order.bot_id, ts=t,
                   queue_ahead_u=order.queue_ahead_u, price_u=order.price_u, side=order.side)

    def _advance_makers(self, until: int, mkey: str | None = None) -> None:
        for key, lst in list(self.resting.items()):
            if mkey is not None and self._mkey(key[0]) != mkey:
                continue
            live = [o for o in lst if o.status == "live"]
            if not live:  # levels with no live order go, so these loops stay short
                del self.resting[key]
                continue
            if len(live) != len(lst):
                self.resting[key] = live
            delay_at = self.rules_for(live[0].asset).taker_delay_at
            if self.settings.isolated_bots:  # each bot queues as if alone
                groups: dict[str, list[Order]] = {}
                for o in live:
                    groups.setdefault(o.bot_id, []).append(o)
                events = [ev for g in groups.values()
                          for ev in advance_level(self.hist, key, g, until, self.settings.queue_model, delay_at, self.halted)]
                events.sort(key=lambda ev: ev.ts)
            else:
                events = advance_level(self.hist, key, live, until, self.settings.queue_model, delay_at, self.halted)
            for ev in events:
                self._book_maker_fill(ev.order, ev.size_u, ev.ts, ev.cause, ev.queue_ahead_before_u)

    def _fill_maker(self, o: Order, size_u: int, ts: int, cause: str, counter: Order | None = None) -> None:
        o.filled_u += size_u
        self._book_maker_fill(o, size_u, ts, cause, o.queue_ahead_u, counter)

    def _book_maker_fill(self, o: Order, size_u: int, ts: int, cause: str, ahead_before: int,
                         counter: Order | None = None) -> None:
        rules = self.rules_for(o.asset)
        o.spent_u += -(-size_u * o.price_u // MICRO) if o.side == BUY else size_u * o.price_u // MICRO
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
        elif o.remaining_u < MIN_REST_U:
            self._kill(o, ts, "remainder below 0.01 shares cancelled")

    def _on_cancel_arrival(self, order: Order) -> None:
        t = order.cancel_arrival_ts
        reason = ""
        if order.status == "live":
            self._advance_makers(t, self._mkey(order.asset))
            if order.status == "live":
                self._finish_cancel(order, t)
            else:
                reason = ERR_DONE
        elif order.status == "held":
            reason = ERR_HELD
            self._emit("cancel_rejected", order_id=order.order_id, bot_id=order.bot_id, reason=ERR_HELD,
                       send_ts=order.cancel_sent_ts)
        elif order.status == "pending":
            reason = ERR_NOT_FOUND  # the cancel overtook the order; the order still arrives
        else:
            reason = ERR_DONE
        if reason:
            order.cancel_arrival_ts = None
        self._emit("cancel_reply", bot_id=order.bot_id, order_id=order.order_id, ts=t,
                   canceled=not reason, reason=reason)

    def _release_rest(self, order: Order, t: int) -> None:
        acc = self.account(order.bot_id)
        if order.amount_u is not None:
            # the fills released their exact cost; release the rest of the budget
            acc.release_cash(from_u(order.amount_u) - order.fill_cost, order.order_id, t)
        else:
            acc.release(order.side, order.asset, order.price_u, order.remaining_u, order.order_id, t)

    def _finish_cancel(self, order: Order, t: int) -> None:
        self._release_rest(order, t)
        picked = order.filled_u
        was_pending = order.reply is None
        order.status = "cancelled"
        self._emit("order_done", order_id=order.order_id, bot_id=order.bot_id, status="cancelled", ts=t,
                   cancel_sent_ts=order.cancel_sent_ts, filled_before_cancel_u=picked)
        if was_pending:  # canceled before it reached the book
            self._reply(order, t, status="canceled")

    def _kill(self, order: Order, t: int, why: str) -> None:
        self._release_rest(order, t)
        order.status = "matched" if order.filled_u else "cancelled"
        self._emit("order_done", order_id=order.order_id, bot_id=order.bot_id, status=order.status, ts=t, note=why)
        if order.reply is None:
            self._reply(order, t, status="matched" if order.filled_u else "canceled")

    def _reject_late(self, order: Order, reason: str, t: int) -> None:
        self._release_rest(order, t)
        order.status = "rejected"
        order.reject_reason = reason
        self._emit("order_rejected", order_id=order.order_id, bot_id=order.bot_id, reason=reason, send_ts=order.send_ts,
                   arrival_ts=order.arrival_ts, ts=t)
        self._reply(order, t, error=reason)

    def _reply(self, order: Order, t: int, *, status: str = "", error: str = "") -> None:
        """The POST /order answer, decided at exchange time ``t``. A
        rejection is HTTP 400 with ``error`` (503 while trading has stopped); a
        "canceled" status is a 200 that the SDK turns into ``RejectedOrder(code="canceled")``."""
        http = 200 if not error else 503 if error == ERR_STOPPED else 400
        order.reply = {"ts": t, "http_status": http, "error": error, "status": status,
                       "order_id": order.order_id if not error else "",
                       "making_amount": str(order.making_amount), "taking_amount": str(order.taking_amount),
                       "trade_ids": list(order.trade_ids)}
        self._emit("order_reply", bot_id=order.bot_id, client_order=order.order_id, **order.reply)

    def _expire_gtd(self, watermark: int, mkey: str | None = None) -> None:
        for key, lst in self.resting.items():
            if mkey is not None and self._mkey(key[0]) != mkey:
                continue
            for o in lst:
                if o.status == "live" and o.order_type == "GTD" and o.expiration_s is not None:
                    eff = (o.expiration_s - self.rules_for(o.asset).gtd_early_expiry_s) * 1000
                    if eff <= watermark:
                        self._release_rest(o, eff)
                        o.status = "expired"
                        self._emit("order_done", order_id=o.order_id, bot_id=o.bot_id, status="expired", ts=eff)

    # -------------------------------------------------------- telemetry
    def _record_fill(self, fill: Fill) -> None:
        self.fills.append(fill)
        self.fill_counts[fill.bot_id] += 1
        self._emit("fill", **fill.__dict__)

    def _record_report(self, order: Order, report: RaceReport) -> None:
        self.reports.append(report)
        self._open_reports.append((order, report))

    def _finalize_reports(self, watermark: int | None = None) -> None:
        keep = []
        for order, rep in self._open_reports:
            ready = watermark if watermark is not None else self.ready_until(self._mkey(order.asset))
            if rep.match_ts + self.settings.race_slack_horizon_ms <= ready:
                finalize_race(self.hist, order, self._depl(order), rep, self.settings.race_curve_offsets_ms,
                              self.settings.race_slack_horizon_ms)
                self._emit("race", **rep.to_dict())
            else:
                keep.append((order, rep))
        self._open_reports = keep

    def flush_reports(self) -> None:
        """Emit reports that are still waiting for their slack horizon (end of run)."""
        for order, rep in self._open_reports:
            finalize_race(self.hist, order, self._depl(order), rep, self.settings.race_curve_offsets_ms,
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
        m.resolved_ts = ev.ts
        # The exchange removes the market's open orders (status INVALID).
        for key, lst in self.resting.items():
            if self._mkey(key[0]) != m.market_id:
                continue
            for o in lst:
                if o.status == "live":
                    self._release_rest(o, ev.ts)
                    o.status = "invalid"
                    self._emit("order_done", order_id=o.order_id, bot_id=o.bot_id, status="invalid", ts=ev.ts,
                               note="market closed")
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

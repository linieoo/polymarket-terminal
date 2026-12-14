"""Race-aware taker matching.

The question this module answers for every marketable order: was the bot in
time for the shares it wanted?

The bot decided on a book it saw at exchange time ``seen_ts``. Its order
reaches the matching engine at ``arrival_ts`` and, on markets with a taker
delay, is matched at ``match_ts = arrival_ts + delay``. Everything that hit the
book between ``seen_ts`` and ``match_ts`` (competitor trades, makers pulling
quotes, other paper bots) happened before the bot's order and is applied first.
Ties at the same millisecond go against the bot.

The result is a fill list and a ``RaceReport`` that says what was seen, what
was left, who took the difference, and how much faster the bot would have
needed to be.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Callable

from .book import BookHistory, LevelHistory
from .mirror import Canon
from .orders import BUY, Order
from .units import MICRO

# ---------------------------------------------------------------- depletion


class Depletion:
    """Liquidity that paper bots took from the real book.

    A paper taker cannot remove orders from the real exchange, so the
    simulator remembers what it took and hides it from later paper orders.
    For each level it tracks D = real size minus the size that would exist if
    the paper fills had been real. A real decrease to size R caps D at R
    (later real traders consume what is left first); a real increase leaves D
    unchanged (new orders are genuinely available).

    Levels are keyed canonically (see ``mirror``), so a take on the Up asks
    also hides that liquidity from bots selling into the mirrored Down bids.
    """

    def __init__(self, canon: Canon | None = None, per_bot: bool = False) -> None:
        self.canon = canon or Canon(enabled=False)
        # (ts, size_u, bot_id, order_id) per canonical level
        self.takes: dict[tuple[str, str, int], list[tuple[int, int, str, str]]] = {}
        # per_bot: every bot only ever sees its own takes (isolated bots, see
        # SimSettings.isolated_bots); use ``view(bot_id)`` to query.
        self.per_bot = per_bot

    def view(self, bot_id: str) -> "BotDepletion":
        return BotDepletion(self, bot_id)

    def add(self, asset: str, book_side: str, price_u: int, ts: int, size_u: int, bot_id: str, order_id: str) -> None:
        k = self.canon.key(asset, book_side, price_u)
        self.takes.setdefault(k, []).append((ts, size_u, bot_id, order_id))
        self.takes[k].sort()

    def prune(self, hist: BookHistory, before: int) -> None:
        """Fold takes older than ``before`` into one take at ``before`` with
        the depletion left at that time (exact for every later query)."""
        for k, takes in list(self.takes.items()):
            if not takes or takes[0][0] >= before:
                continue
            lv = hist.levels.get(k)
            rest = [x for x in takes if x[0] >= before]
            if self.per_bot:
                folded = []
                for bot in sorted({x[2] for x in takes if x[0] < before}):
                    d = self.amount(lv, before - 1, only_bot=bot) if lv is not None else 0
                    if d > 0:
                        folded.append((before - 1, d, bot, "pruned"))
                self.takes[k] = folded + rest
            else:
                d = self.amount(lv, before - 1) if lv is not None else 0
                self.takes[k] = ([(before - 1, d, "pruned", "pruned")] if d > 0 else []) + rest
            if not self.takes[k]:
                del self.takes[k]

    def amount(self, level: LevelHistory, t: int, exclude_order: str | None = None,
               only_bot: str | None = None) -> int:
        k = self.canon.key(level.asset, level.side, level.price_u)
        takes = [x for x in self.takes.get(k, []) if x[0] <= t and (only_bot is None or x[2] == only_bot)]
        if not takes:
            return 0
        first = takes[0][0]
        changes = level.changes_between(first - 1, t)
        d = 0
        ci = ti = 0
        while ci < len(changes) or ti < len(takes):
            # A change at the same ms as a take happened before it.
            if ci < len(changes) and (ti >= len(takes) or changes[ci].ts <= takes[ti][0]):
                ch = changes[ci]
                if ch.delta < 0:
                    d = min(d, ch.size_after)
                ci += 1
            else:
                ts, size, bot, oid = takes[ti]
                if oid != exclude_order:
                    d += size
                ti += 1
        return max(0, d)

    def taken_between(self, asset: str, book_side: str, price_u: int, t0: int, t1: int) -> list[tuple[int, int, str, str]]:
        k = self.canon.key(asset, book_side, price_u)
        return [x for x in self.takes.get(k, []) if t0 < x[0] <= t1]


class BotDepletion:
    """One bot's view of the depletion: only its own takes (isolated bots)."""

    def __init__(self, base: Depletion, bot_id: str) -> None:
        self.base = base
        self.bot_id = bot_id
        self.canon = base.canon

    def add(self, *args) -> None:
        self.base.add(*args)

    def amount(self, level: LevelHistory, t: int, exclude_order: str | None = None) -> int:
        return self.base.amount(level, t, exclude_order, only_bot=self.bot_id)

    def taken_between(self, asset: str, book_side: str, price_u: int, t0: int, t1: int) -> list[tuple[int, int, str, str]]:
        return [x for x in self.base.taken_between(asset, book_side, price_u, t0, t1) if x[2] == self.bot_id]


# ------------------------------------------------------------------- report


@dataclass
class RaceReport:
    order_id: str
    bot_id: str
    asset: str
    side: str
    limit_price_u: int
    wanted_u: int
    order_type: str

    # timeline (exchange ms) and its legs
    seen_ts: int
    send_ts: int
    arrival_ts: int
    match_ts: int
    feed_delay_ms: int
    decision_ms: int  # send - seen - feed delay (bot thinking time)
    order_leg_ms: int  # arrival - send
    taker_delay_ms: int  # match - arrival
    race_window_ms: int  # match - seen

    # liquidity within the limit price
    seen_available_u: int
    seen_best_price_u: int | None
    match_available_u: int
    filled_u: int
    avg_fill_price_u: int | None
    slippage_u: int | None  # avg fill price worse than seen best (+ = worse)

    outcome: str  # WON, PARTIAL, LOST, NOTHING_SEEN, IMPROVED
    # who took the liquidity between seen and match
    lost_to_trades_u: int
    lost_to_cancels_u: int
    added_u: int
    lost_to_bots_u: int
    competitor_trades: list[dict] = field(default_factory=list)
    first_competitor_trade_before_match_ms: int | None = None

    # how much faster the bot needed to be to get min(wanted, seen) shares
    target_u: int = 0
    required_lead_ms: int | None = None
    # fillable size if the order had matched at match_ts + offset
    fill_curve: dict[int, int] = field(default_factory=dict)
    # how much later the bot could have matched and still got what it got
    slack_ms: int | None = None
    slack_final: bool = False
    stp_cancelled_u: int = 0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["fill_curve"] = {str(k): v for k, v in self.fill_curve.items()}
        return d


# ----------------------------------------------------------------- matching

VirtualMakersFn = Callable[[str, str, int, int], list[Order]]


def _in_limit(order: Order, price_u: int) -> bool:
    return price_u <= order.price_u if order.side == BUY else price_u >= order.price_u


def limit_levels(hist: BookHistory, order: Order) -> list[LevelHistory]:
    side = order.book_side_taken
    prices = [p for p in hist.prices(order.asset, side) if _in_limit(order, p)]
    prices.sort(reverse=(order.side != BUY))  # best price first
    return [hist.level(order.asset, side, p) for p in prices]


def available_at(levels: list[LevelHistory], depletion: Depletion, t: int, exclude_order: str | None = None) -> int:
    total = 0
    for lv in levels:
        total += max(0, lv.size_at(t) - depletion.amount(lv, t, exclude_order=exclude_order))
    return total


@dataclass
class PlannedFill:
    price_u: int
    size_u: int
    source: str  # "real" or "bot"
    maker_order: Order | None = None


def plan_taker(
    hist: BookHistory,
    order: Order,
    depletion: Depletion,
    virtual_makers: VirtualMakersFn | None,
    t: int,
) -> tuple[list[PlannedFill], int, bool]:
    """Walk the book as of exchange time ``t``.

    Returns (fills, stp_cancelled_size, stp_hit). Paper maker orders from other
    bots sit in the queue at their estimated position; reaching the bot's own
    resting order cancels the rest of the taker order (NEX self-trade rule).
    A market BUY by spend (``order.amount_u``) takes as many shares at each
    price as its remaining budget pays for.
    """
    remaining = order.remaining_u
    budget = order.budget_left_u
    plan: list[PlannedFill] = []

    def room(price_u: int) -> int:
        return remaining if budget is None else budget * MICRO // price_u

    def use(price_u: int, size_u: int) -> None:
        nonlocal remaining, budget
        remaining -= size_u
        if budget is not None:
            budget -= -(-size_u * price_u // MICRO)

    for lv in limit_levels(hist, order):
        if room(lv.price_u) <= 0:
            break
        real = max(0, lv.size_at(t) - depletion.amount(lv, t))
        makers = virtual_makers(order.asset, lv.side, lv.price_u, t) if virtual_makers else []
        makers = sorted(makers, key=lambda m: (m.rested_at or 0))  # time priority
        used_real = 0
        for mk in makers:
            ahead = max(0, min(real, mk.queue_ahead_u) - used_real)
            take = min(ahead, room(lv.price_u))
            if take:
                plan.append(PlannedFill(lv.price_u, take, "real"))
                used_real += take
                use(lv.price_u, take)
            if room(lv.price_u) <= 0:
                break
            if mk.bot_id == order.bot_id:
                return plan, room(lv.price_u), True
            take = min(mk.remaining_u, room(lv.price_u))
            if take:
                plan.append(PlannedFill(lv.price_u, take, "bot", mk))
                use(lv.price_u, take)
            if room(lv.price_u) <= 0:
                break
        if room(lv.price_u) > 0:
            take = min(real - used_real, room(lv.price_u))
            if take > 0:
                plan.append(PlannedFill(lv.price_u, take, "real"))
                use(lv.price_u, take)
    return plan, 0, False


def plan_fills_all(order: Order, plan: list[PlannedFill]) -> bool:
    """Whether ``plan`` fills the order completely (FOK). A spend order is
    complete when less than one cent of its budget would be left."""
    if order.amount_u is None:
        return sum(p.size_u for p in plan) >= order.remaining_u
    spent = sum(-(-p.size_u * p.price_u // MICRO) for p in plan)
    return order.budget_left_u - spent < 10_000


def build_race_report(
    hist: BookHistory,
    order: Order,
    depletion: Depletion,
    plan: list[PlannedFill],
    curve_offsets: tuple[int, ...],
    stp_cancelled: int = 0,
) -> RaceReport:
    """Explain the race for one marketable order. Call before the order's own
    fills are added to ``depletion``."""
    m = order.match_ts if order.match_ts is not None else order.arrival_ts
    seen = order.seen_ts
    levels = limit_levels(hist, order)

    def F(t: int) -> int:
        return available_at(levels, depletion, t)

    seen_avail = F(seen)
    match_avail = F(m)
    seen_best = None
    for lv in levels:
        if lv.size_at(seen) > 0:
            seen_best = lv.price_u
            break

    filled = sum(p.size_u for p in plan)
    avg = None
    slip = None
    if filled:
        avg = round(sum(p.price_u * p.size_u for p in plan) / filled)
        if seen_best is not None:
            slip = (avg - seen_best) if order.side == BUY else (seen_best - avg)

    lost_trades = lost_cancels = added = 0
    change_ts: set[int] = set()
    for lv in levels:
        for ch in lv.changes_between(seen, m):
            lost_trades += ch.trade_part
            lost_cancels += ch.cancel_part
            added += ch.add_part
            change_ts.add(ch.ts)
    lost_bots = 0
    for lv in levels:
        for ts, size, bot, _oid in depletion.taken_between(order.asset, lv.side, lv.price_u, seen, m):
            lost_bots += size
            change_ts.add(ts)

    prices_in_limit = {lv.price_u for lv in levels}
    comp = [
        {"ts": ts, "price_u": p, "size_u": size, "ms_before_match": m - ts}
        for ts, _ing, p, size in hist.mirrored_trades_between(order.asset, seen, m)
        if p in prices_in_limit or _in_limit(order, p)
    ]
    first_comp = max((c["ms_before_match"] for c in comp), default=None)

    wanted = order.remaining_u  # remaining at match, before this match's fills
    target = min(wanted, seen_avail) if seen_avail > 0 else wanted
    if seen_avail <= 0 and filled == 0:
        outcome = "NOTHING_SEEN"
    elif filled >= wanted or filled == target:
        outcome = "WON"
    elif filled > target:
        outcome = "IMPROVED"  # more than it saw, less than it wanted
    elif filled == 0:
        outcome = "LOST"
    else:
        outcome = "PARTIAL"

    lead: int | None
    if match_avail >= target:
        lead = 0
    else:
        lead = None
        # F is a step function; the latest moment it was still >= target is
        # 1 ms before the change that took it below.
        candidates = sorted({t - 1 for t in change_ts if seen < t <= m} | {seen}, reverse=True)
        for t in candidates:
            if t <= m and F(t) >= target:
                lead = m - t
                break

    curve: dict[int, int] = {}
    for off in curve_offsets:
        t = m + off
        if off <= 0 and t >= seen:
            curve[off] = min(wanted, F(t))

    return RaceReport(
        order_id=order.order_id,
        bot_id=order.bot_id,
        asset=order.asset,
        side=order.side,
        limit_price_u=order.price_u,
        wanted_u=wanted,
        order_type=order.order_type,
        seen_ts=seen,
        send_ts=order.send_ts,
        arrival_ts=order.arrival_ts,
        match_ts=m,
        feed_delay_ms=order.seen_feed_delay_ms,
        decision_ms=order.send_ts - seen - order.seen_feed_delay_ms,
        order_leg_ms=order.arrival_ts - order.send_ts,
        taker_delay_ms=m - order.arrival_ts,
        race_window_ms=m - seen,
        seen_available_u=seen_avail,
        seen_best_price_u=seen_best,
        match_available_u=match_avail,
        filled_u=filled,
        avg_fill_price_u=avg,
        slippage_u=slip,
        outcome=outcome,
        lost_to_trades_u=lost_trades,
        lost_to_cancels_u=lost_cancels,
        added_u=added,
        lost_to_bots_u=lost_bots,
        competitor_trades=comp,
        first_competitor_trade_before_match_ms=first_comp,
        target_u=target,
        required_lead_ms=lead,
        fill_curve=curve,
        stp_cancelled_u=stp_cancelled,
    )


def finalize_race(hist: BookHistory, order: Order, depletion: Depletion, report: RaceReport,
                  curve_offsets: tuple[int, ...], horizon_ms: int) -> None:
    """Fill in the forward-looking parts of a report once the feed has moved
    past ``match_ts + horizon_ms``.

    Depletion here excludes this order's own take, so the curve and slack
    describe the book as competitors left it.
    """
    m = report.match_ts
    levels = limit_levels(hist, order)

    def F(t: int) -> int:
        return available_at(levels, depletion, t, exclude_order=order.order_id)

    for off in curve_offsets:
        if off > 0:
            report.fill_curve[off] = min(report.wanted_u, F(m + off))
    if report.filled_u <= 0:
        report.slack_ms = None
    else:
        ts = sorted({ch.ts for lv in levels for ch in lv.changes_between(m, m + horizon_ms)})
        report.slack_ms = horizon_ms
        for t in ts:
            if F(t) < report.filled_u:
                report.slack_ms = t - m
                break
    report.slack_final = True

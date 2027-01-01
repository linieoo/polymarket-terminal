"""Queue position and fills for paper maker orders.

A paper order never sits in the real queue, so its fills are inferred from
what happens to the real book around its price, in exchange-time order:

- Joining: everything displayed at the level when the order starts resting
  (changes at the same ms included) is ahead of it.
- Trade prints at our price eat the queue ahead first; what goes past it
  fills us. The print size is used rather than the drop in displayed size, so
  volume that traded against orders we could not see still reaches us.
- Cancels at the level are split between ahead and behind by the queue model.
  The queue ahead can never be larger than what is displayed.
- New size at the level joins behind us.
- A trade print at a worse price than ours means a taker went through our
  level, so we fill (up to that print's size).
- New real orders on the other side at a price that crosses ours only rest
  because our order is not really there. Next to it they would be marketable:
  the exchange holds them for the taker delay (a post-only one it refuses), and
  a resting order may be cancelled all that time. So they fill us, up to the
  size added, one taker delay after they appear, if our order is still there.
  The rest of a taker order printed at the same ms has its delay behind it and
  fills us at once.
- Prints and crossing adds that happen while the other side already crosses
  our price belong to that crossing liquidity and are not counted twice.
- Paper orders at the same level have time priority among themselves: volume
  that one bot's order absorbs does not reach the bots queued behind it.
- Cancel race: changes up to and including the cancel's arrival ms still hit
  the order. Only after that is it off the book.

Taker side on trade prints is not relied on (its meaning is not verified).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .book import BookHistory, LevelChange
from .events import ASK, BID
from .orders import BUY, SELL, Order

END_OF_MS = 1 << 62  # ingest sentinel: "everything at this ms"


@dataclass
class MakerFillEvent:
    order: Order
    ts: int
    size_u: int
    cause: str  # "queue" (trades at our price), "through" (trade at a worse price), "crossed" (new opposite order)
    queue_ahead_before_u: int


def join_queue(hist: BookHistory, order: Order, t: int, key: tuple[str, str, int] | None = None) -> None:
    """Start resting at exchange time ``t``. Ties at ``t`` are ahead of us.
    ``key`` is the canonical level (see ``mirror``); defaults to the order's own."""
    asset, side, price = key or (order.asset, order.book_side_rests, order.price_u)
    lv = hist.level(asset, side, price)
    order.queue_ahead_u = lv.size_at(t)
    order.behind_u = 0
    order.processed_until = (t, END_OF_MS)
    order.rested_at = t


def _split_cancel(order: Order, cancel_u: int, model: str) -> None:
    ahead, behind = order.queue_ahead_u, order.behind_u
    if model == "optimistic":
        a = min(cancel_u, ahead)
        order.queue_ahead_u -= a
        order.behind_u = max(0, behind - (cancel_u - a))
    elif model == "proportional":
        tot = ahead + behind
        a = round(cancel_u * ahead / tot) if tot else 0
        a = min(a, ahead)
        order.queue_ahead_u -= a
        order.behind_u = max(0, behind - (cancel_u - a))
    else:  # pessimistic
        b = min(cancel_u, behind)
        order.behind_u -= b
        order.queue_ahead_u = max(0, ahead - (cancel_u - b))


def _worse(side: str, price_u: int, p: int) -> bool:
    """A trade price a taker could only reach by passing our level."""
    return p < price_u if side == BUY else p > price_u


def _crosses(side: str, price_u: int, opposite_p: int) -> bool:
    return opposite_p <= price_u if side == BUY else opposite_p >= price_u


def _lifts_opposite(hist: BookHistory, asset: str, opp_side: str, p: int, t: int) -> bool:
    """True if real orders on the other side rested at ``p`` when a print at
    ``p`` happened: the print is someone taking that liquidity, not a taker
    coming through our side of the book."""
    lv = hist.levels.get((asset, opp_side, p))
    if lv is None:
        return False
    if lv.size_at(t - 1) > 0:
        return True
    ours = hist.levels.get((asset, BID if opp_side == ASK else ASK, p))
    if ours is not None and ours.size_at(t - 1) > 0:
        return False  # it took what rested on our side; what shows on the other side now is the rest of that order
    return any(ch.add_part > 0 for ch in lv.changes_between(t - 1, t))


def advance_level(hist: BookHistory, key: tuple[str, str, int], orders: list[Order], until_ts: int,
                  queue_model: str, delay_at: Callable[[int], int] = lambda ts: 0,
                  halted: Callable[[int], bool] = lambda ts: False) -> list[MakerFillEvent]:
    """Apply real activity up to ``until_ts`` to the paper orders resting at
    one canonical price level ``key`` = (asset, book side, price). Orders may
    be on either outcome token of the market. ``orders`` must be in time
    priority (first rested first). ``delay_at`` gives the market's taker delay
    at an exchange time (ms), ``halted`` whether trading had stopped then: new
    orders on the other side cross nothing in that time."""
    live = [o for o in orders if o.status == "live" and o.remaining_u > 0]
    if not live:
        return []
    asset, rest_side, price = key
    side = BUY if rest_side == BID else SELL  # the canonical order side
    opp_side = ASK if rest_side == BID else BID

    def stop_of(o: Order) -> int:
        return until_ts if o.cancel_arrival_ts is None else min(until_ts, o.cancel_arrival_ts)

    start = min(o.processed_until for o in live)
    stop = max(stop_of(o) for o in live)
    if stop < start[0]:
        return []

    # (ts, ingest, kind, payload)
    items: list[tuple[int, int, str, object]] = []
    lv = hist.level(asset, rest_side, price)
    for ch in lv.changes_between(start[0] - 1, stop):
        items.append((ch.ts, ch.ingest, "level", ch))
    # Crossing orders that appeared up to one taker delay ago can still be on their way to us.
    since = start[0] - 1 - max(delay_at(start[0] - 1000), delay_at(stop))
    sweeps = set()  # when a taker on the other side traded: what is left of that order hits at once
    for ts, ingest, p, size in hist.mirrored_trades_between(asset, since, stop):
        if not _lifts_opposite(hist, asset, opp_side, p, ts):
            sweeps.add(ts)
        if ts <= start[0] - 1:
            continue
        if p == price:
            items.append((ts, ingest, "print", size))
        elif _worse(side, price, p):
            items.append((ts, ingest, "through", (p, size)))
    # new liquidity on the other side at or through our price; by price, then time,
    # the order a walk over the crossing levels would give (ties keep it in the sort below)
    crossed = [(p, ch) for p, ch in hist.side_changes_between(asset, opp_side, since, stop)
               if ch.add_part > 0 and _crosses(side, price, p)]
    crossed.sort(key=lambda x: x[0])
    for _, ch in crossed:
        at = ch.ts if ch.ts in sweeps else ch.ts + delay_at(ch.ts)
        if start[0] - 1 < at <= stop and not halted(at):
            items.append((at, ch.ingest, "crossed", ch))
    # Within one message, the trade (print) comes before the book change it caused.
    order_of = {"print": 0, "through": 0, "crossed": 1, "level": 2}
    items.sort(key=lambda x: (x[0], x[1], order_of[x[2]]))

    out: list[MakerFillEvent] = []
    for ts, ingest, kind, payload in items:
        targets = [o for o in live if o.remaining_u > 0 and (ts, ingest) > o.processed_until and ts <= stop_of(o)
                   and (kind != "crossed" or (o.rested_at or 0) < payload.ts)]
        if not targets:
            continue
        if kind == "level":
            ch: LevelChange = payload  # type: ignore[assignment]
            for o in targets:
                # Trades are taken from prints; here only cancels and adds.
                if ch.cancel_part:
                    _split_cancel(o, ch.cancel_part, queue_model)
                if ch.add_part:
                    o.behind_u += ch.add_part
                o.queue_ahead_u = min(o.queue_ahead_u, ch.size_after)
        elif kind == "print":
            # A print against real orders resting on the other side at our
            # price belongs to that crossing liquidity (see "crossed").
            if not _lifts_opposite(hist, asset, opp_side, price, ts):
                volume = payload  # type: ignore[assignment]
                consumed = 0
                for o in targets:
                    avail = volume - consumed
                    if avail <= 0:
                        break
                    before = o.queue_ahead_u
                    eat = min(o.queue_ahead_u, avail)
                    o.queue_ahead_u -= eat
                    past = avail - eat
                    fill = min(past, o.remaining_u)
                    if fill:
                        o.filled_u += fill
                        consumed += fill
                        out.append(MakerFillEvent(o, ts, fill, "queue", before))
                    o.behind_u = max(0, o.behind_u - (past - fill))
        elif kind in ("through", "crossed"):
            if kind == "crossed":
                ch = payload  # type: ignore[assignment]
                volume = ch.add_part  # each new crossing order is new liquidity
            else:
                q, size = payload  # type: ignore[misc]
                volume = 0 if _lifts_opposite(hist, asset, opp_side, q, ts) else size
            consumed = 0
            for o in targets:
                avail = volume - consumed
                if avail <= 0:
                    break
                before = o.queue_ahead_u
                fill = min(avail, o.remaining_u)
                o.filled_u += fill
                o.queue_ahead_u = 0
                consumed += fill
                out.append(MakerFillEvent(o, ts, fill, kind, before))
        for o in targets:
            o.processed_until = (ts, ingest)

    for o in live:
        s = stop_of(o)
        if o.processed_until < (s, END_OF_MS):
            o.processed_until = (s, END_OF_MS)
    return out

"""Time-indexed L2 order books.

Unlike a normal book that only knows "now", this keeps the full history of
every price level so the simulator can ask what the book looked like at any
exchange millisecond. That is what lets it decide whether a bot's order would
have reached a level before a competitor did.

Each change to a level is split into the part caused by trades, the part
caused by cancels and the part caused by new orders. Trade prints and book
updates arrive as separate messages in either order, so attribution is
revised when a late trade print arrives.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field

from .events import ASK, BID, BookSnapshot, FeedEvent, LevelUpdate, TradePrint


@dataclass(slots=True)
class LevelChange:
    ts: int
    ingest: int
    size_after: int
    delta: int
    trade_part: int = 0  # portion of a decrease attributed to trades (>= 0)
    cancel_part: int = 0  # portion of a decrease not explained by trades (>= 0)
    add_part: int = 0  # increase (>= 0)
    from_snapshot: bool = False


@dataclass
class LevelHistory:
    asset: str
    side: str
    price_u: int
    changes: list[LevelChange] = field(default_factory=list)
    _ts: list[int] = field(default_factory=list)

    def append(self, ch: LevelChange) -> None:
        # Feed events are applied in ingest order; exchange timestamps can be
        # slightly out of order across messages, so insert sorted by ts.
        i = bisect.bisect_right(self._ts, ch.ts)
        self.changes.insert(i, ch)
        self._ts.insert(i, ch.ts)

    def size_at(self, t: int) -> int:
        """Size after every change with ts <= t (ties count as before us)."""
        i = bisect.bisect_right(self._ts, t)
        return self.changes[i - 1].size_after if i else 0

    def changes_between(self, t0: int, t1: int) -> list[LevelChange]:
        """Changes with t0 < ts <= t1."""
        a = bisect.bisect_right(self._ts, t0)
        b = bisect.bisect_right(self._ts, t1)
        return self.changes[a:b]

    def current(self) -> int:
        return self.changes[-1].size_after if self.changes else 0


@dataclass
class _PendingTrade:
    ts: int
    price_u: int
    remaining_u: int
    print: TradePrint


class BookHistory:
    """All levels of all assets, with trade-vs-cancel attribution."""

    def __init__(self, attribution_window_ms: int = 50) -> None:
        self.window = attribution_window_ms
        self.levels: dict[tuple[str, str, int], LevelHistory] = {}
        self.trades: dict[str, list[TradePrint]] = {}
        self._trade_ts: dict[str, list[int]] = {}
        self._pending_trades: dict[tuple[str, int], list[_PendingTrade]] = {}
        self.watermark: int = 0  # highest exchange ts applied
        self.last_seq: dict[str, tuple[int | None, int | None]] = {}
        self.gaps: list[tuple[str, int]] = []  # (asset, ts) where a seq gap was seen

    # ----------------------------------------------------------------- access
    def level(self, asset: str, side: str, price_u: int) -> LevelHistory:
        key = (asset, side, price_u)
        lv = self.levels.get(key)
        if lv is None:
            lv = LevelHistory(asset, side, price_u)
            self.levels[key] = lv
        return lv

    def prices(self, asset: str, side: str) -> list[int]:
        return sorted(p for (a, s, p) in self.levels if a == asset and s == side)

    def best(self, asset: str, side: str, t: int) -> int | None:
        best = None
        for p in self.prices(asset, side):
            if self.level(asset, side, p).size_at(t) > 0:
                if best is None or (side == BID and p > best) or (side == ASK and p < best):
                    best = p
        return best

    def trades_between(self, asset: str, t0: int, t1: int) -> list[TradePrint]:
        ts = self._trade_ts.get(asset, [])
        a = bisect.bisect_right(ts, t0)
        b = bisect.bisect_right(ts, t1)
        return self.trades.get(asset, [])[a:b]

    # ------------------------------------------------------------------ apply
    def apply(self, ev: FeedEvent) -> list[LevelChange]:
        self.watermark = max(self.watermark, ev.ts)
        if isinstance(ev, BookSnapshot):
            last_epoch, last_seq = self.last_seq.get(ev.asset, (None, None))
            if ev.epoch is not None and ev.epoch == last_epoch and last_seq is not None and (ev.seq or 0) < last_seq:
                return []  # an older book than what we already applied
            return self._apply_snapshot(ev)
        if isinstance(ev, LevelUpdate):
            if not self._check_seq(ev.asset, ev.epoch, ev.seq, ev.ts):
                return []
            ch = self._set_level(ev.asset, ev.side, ev.price_u, ev.size_u, ev.ts, ev.ingest)
            return [ch] if ch else []
        if isinstance(ev, TradePrint):
            self._apply_trade(ev)
        return []

    def _check_seq(self, asset: str, epoch: str | None, seq: int | None, ts: int) -> bool:
        """Market-feed sequencing (docs: nex/market-feed-sequencing). Returns
        False for a duplicate. A gap or a new epoch is recorded and the update
        is still applied; the recorder resubscribes, and the next ``book``
        repairs the level sizes."""
        last_epoch, last_seq = self.last_seq.get(asset, (None, None))
        if seq is None or epoch is None:
            if last_epoch is not None:
                self.gaps.append((asset, ts))
            return True
        if last_epoch is None:  # cursor unsequenced (after the subscribe snapshot): adopt
            self.last_seq[asset] = (epoch, seq)
            return True
        if epoch != last_epoch:
            self.gaps.append((asset, ts))
            self.last_seq[asset] = (epoch, seq)
            return True
        if seq <= last_seq:
            return False
        if seq > last_seq + 1:
            self.gaps.append((asset, ts))
        self.last_seq[asset] = (epoch, seq)
        return True

    def _apply_snapshot(self, ev: BookSnapshot) -> list[LevelChange]:
        out: list[LevelChange] = []
        for side, levels in ((BID, ev.bids), (ASK, ev.asks)):
            new = {p: s for p, s in levels}
            for p in set(self.prices(ev.asset, side)) | set(new):
                ch = self._set_level(ev.asset, side, p, new.get(p, 0), ev.ts, ev.ingest, snapshot=True)
                if ch:
                    out.append(ch)
        self.last_seq[ev.asset] = (ev.epoch, ev.seq)
        return out

    def _set_level(self, asset, side, price_u, size_u, ts, ingest, snapshot=False) -> LevelChange | None:
        lv = self.level(asset, side, price_u)
        before = lv.size_at(ts)
        delta = size_u - before
        if delta == 0 and lv.changes:
            return None
        ch = LevelChange(ts=ts, ingest=ingest, size_after=size_u, delta=delta, from_snapshot=snapshot)
        if delta > 0:
            ch.add_part = delta
        elif delta < 0:
            # NEX sends a full book after every trade, so snapshot drops are
            # attributed to trade prints like any other decrease.
            ch.cancel_part = -delta
            self._attribute_decrease(asset, price_u, ch)
        lv.append(ch)
        return ch

    def _attribute_decrease(self, asset: str, price_u: int, ch: LevelChange) -> None:
        for pt in self._pending_trades.get((asset, price_u), []):
            if pt.remaining_u <= 0 or abs(pt.ts - ch.ts) > self.window:
                continue
            take = min(pt.remaining_u, ch.cancel_part)
            pt.remaining_u -= take
            ch.cancel_part -= take
            ch.trade_part += take
            if ch.cancel_part == 0:
                break

    def _apply_trade(self, ev: TradePrint) -> None:
        lst = self.trades.setdefault(ev.asset, [])
        tsl = self._trade_ts.setdefault(ev.asset, [])
        i = bisect.bisect_right(tsl, ev.ts)
        lst.insert(i, ev)
        tsl.insert(i, ev.ts)
        pt = _PendingTrade(ev.ts, ev.price_u, ev.size_u, ev)
        # A book update that already arrived may need re-attribution.
        for side in (BID, ASK):
            key = (ev.asset, side, ev.price_u)
            lv = self.levels.get(key)
            if not lv:
                continue
            for ch in lv.changes_between(ev.ts - self.window - 1, ev.ts + self.window):
                if pt.remaining_u <= 0:
                    break
                if ch.cancel_part > 0:
                    take = min(pt.remaining_u, ch.cancel_part)
                    ch.cancel_part -= take
                    ch.trade_part += take
                    pt.remaining_u -= take
        pend = self._pending_trades.setdefault((ev.asset, ev.price_u), [])
        pend.append(pt)
        # keep the pending list short
        cutoff = self.watermark - 10 * self.window
        self._pending_trades[(ev.asset, ev.price_u)] = [p for p in pend if p.ts >= cutoff and p.remaining_u > 0]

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
        # out of order across messages, so insert sorted by ts. Sizes are
        # absolute, so only the next change's delta needs recomputing.
        i = bisect.bisect_right(self._ts, ch.ts)
        self.changes.insert(i, ch)
        self._ts.insert(i, ch.ts)
        if i + 1 < len(self.changes):
            nxt = self.changes[i + 1]
            d = nxt.size_after - ch.size_after
            nxt.delta = d
            if d >= 0:
                nxt.add_part, nxt.trade_part, nxt.cancel_part = d, 0, 0
            else:
                nxt.add_part = 0
                nxt.trade_part = min(nxt.trade_part, -d)
                nxt.cancel_part = -d - nxt.trade_part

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

    def __init__(self, attribution_window_ms: int = 50, canon=None) -> None:
        self.window = attribution_window_ms
        # mirror.Canon: Up/Down are one book; set by the exchange
        self.canon = canon
        self._applied_prints: dict[tuple, list[tuple[int, int]]] = {}  # canonical level -> [(ts, size)]
        self.levels: dict[tuple[str, str, int], LevelHistory] = {}
        self._prices: dict[tuple[str, str], set[int]] = {}  # (asset, side) -> prices with a history
        # every level change of one side of one asset, by time: (asset, side) -> (ts list, (price, change) list)
        self._side: dict[tuple[str, str], tuple[list[int], list[tuple[int, LevelChange]]]] = {}
        self.trades: dict[str, list[TradePrint]] = {}
        self._trade_ts: dict[str, list[int]] = {}
        self._pending_trades: dict[tuple[str, int], list[_PendingTrade]] = {}
        self.watermark: int = 0  # highest exchange ts applied
        self.market_wm: dict[str, int] = {}  # market (first token) -> highest ts applied
        self.last_seq: dict[str, tuple[int | None, int | None]] = {}
        self.gaps: list[tuple[str, int]] = []  # (asset, ts) where a seq gap was seen
        # Feed holes: stretches of exchange time where the recording misses
        # messages of a market, so its book is not known. A hole opens at the
        # market's last good timestamp (a seq gap, or the connection dropped)
        # and closes at the next full book.
        self.gap_open: dict[str, tuple[int, str]] = {}  # market key -> (start, kind)
        self.holes: dict[str, list[tuple[int, int]]] = {}  # market key -> closed (start, end)
        self.new_holes: list[tuple[str, int, int, str]] = []  # (market key, start, end, kind), drained by the runner
        self._prev_wm = 0

    # ----------------------------------------------------------------- access
    def level(self, asset: str, side: str, price_u: int) -> LevelHistory:
        key = (asset, side, price_u)
        lv = self.levels.get(key)
        if lv is None:
            lv = LevelHistory(asset, side, price_u)
            self.levels[key] = lv
            self._prices.setdefault((asset, side), set()).add(price_u)
        return lv

    def prices(self, asset: str, side: str) -> list[int]:
        return sorted(self._prices.get((asset, side), ()))

    def side_changes_between(self, asset: str, side: str, t0: int, t1: int) -> list[tuple[int, LevelChange]]:
        """(price, change) of every level on one side with t0 < ts <= t1, in
        time order (as each level's own history orders them)."""
        got = self._side.get((asset, side))
        if got is None:
            return []
        tsl, chs = got
        return chs[bisect.bisect_right(tsl, t0):bisect.bisect_right(tsl, t1)]

    def prune(self, before: int) -> int:
        """Forget history older than ``before`` (exchange ms), keeping each
        level's last change before it as the starting size. Levels that are
        empty since before then are dropped. Returns changes removed."""
        removed = 0
        for key in list(self.levels):
            lv = self.levels[key]
            i = bisect.bisect_right(lv._ts, before)
            if i == len(lv.changes) and lv.changes and lv.changes[-1].size_after == 0:
                removed += len(lv.changes)
                del self.levels[key]
                self._prices.get((key[0], key[1]), set()).discard(key[2])
                continue
            if i > 1:
                del lv.changes[:i - 1]
                del lv._ts[:i - 1]
                removed += i - 1
        for tsl, chs in self._side.values():  # queries never reach back to ``before`` (see the engine's prune)
            j = bisect.bisect_right(tsl, before)
            if j:
                del tsl[:j]
                del chs[:j]
        for k, hs in self.holes.items():
            j = 0
            while j < len(hs) and hs[j][1] < before - 3_600_000:
                j += 1
            if j:
                del hs[:j]
        for asset, lst in self.trades.items():
            tsl = self._trade_ts[asset]
            j = bisect.bisect_left(tsl, before)
            if j:
                del lst[:j]
                del tsl[:j]
        # dedup memory of prints: only the last few ms matter
        for key in list(self._applied_prints):
            lst = [x for x in self._applied_prints[key] if x[0] >= before]
            if lst:
                self._applied_prints[key] = lst
            else:
                del self._applied_prints[key]
        return removed

    def forget_assets(self, assets) -> int:
        """Drop everything kept about these tokens (a market that ended long
        ago: nobody can trade or ask about it any more). Returns changes removed."""
        assets = set(assets)
        removed = 0
        for key in [k for k in self.levels if k[0] in assets]:
            removed += len(self.levels.pop(key).changes)
        for d in (self._prices, self._side):
            for key in [k for k in d if k[0] in assets]:
                del d[key]
        for d in (self.trades, self._trade_ts):
            for a in assets:
                d.pop(a, None)
        for key in [k for k in self._pending_trades if k[0] in assets]:
            del self._pending_trades[key]
        for key in [k for k in self._applied_prints if k[0] in assets]:
            del self._applied_prints[key]
        return removed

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

    def mirrored_trades_between(self, asset: str, t0: int, t1: int) -> list[tuple[int, int, int, int]]:
        """Trades in (t0, t1] on this token and, mapped to this token's prices
        (1 - p), on the other token of the market: (ts, ingest, price_u, size_u).
        The exchange may print a trade on one token only (measured 13 Dec), or
        on both; a pair within a few ms with the same size is counted once."""
        own = [(tp.ts, tp.ingest, tp.price_u, tp.size_u) for tp in self.trades_between(asset, t0, t1)]
        sib = self.canon.sibling(asset) if (self.canon is not None and self.canon.enabled) else None
        if not sib:
            return own
        out = list(own)
        for tp in self.trades_between(sib, t0, t1):
            p = 1_000_000 - tp.price_u
            if any(abs(ts - tp.ts) <= self.PRINT_DEDUP_MS and pr == p and sz == tp.size_u for ts, _, pr, sz in own):
                continue
            out.append((tp.ts, tp.ingest, p, tp.size_u))
        out.sort()
        return out

    # ------------------------------------------------------------------ apply
    def market_key(self, asset: str) -> str:
        return self.canon.primary(asset) if self.canon is not None else asset

    def market_watermark(self, asset: str) -> int:
        """Newest exchange ts seen on this asset's market (both tokens).

        A market's messages arrive in order, except that the unsequenced
        subscribe snapshot comes from a fresh cache while the incremental
        stream may run up to ~0.8 s behind (measured 14 Dec, during slow-reader
        bursts). Such a snapshot does not move the market's clock; the deltas
        that follow it are inserted before it by timestamp, and since level
        sizes are absolute the history stays right."""
        return self.market_wm.get(self.market_key(asset), 0)

    # ------------------------------------------------------------------ holes
    def _open_hole(self, asset: str, start: int, kind: str) -> None:
        self.gap_open.setdefault(self.market_key(asset), (start, kind))

    def disconnect(self, live=None) -> None:
        """The recording's connection dropped: every market's book is unknown
        from its last message until its next full book. ``live(market key)``
        leaves out markets that are over (no full book will come to close
        their hole, so it would run to the end of the recording)."""
        for k, wm in self.market_wm.items():
            if live is None or live(k):
                self.gap_open.setdefault(k, (wm, "disconnect"))

    def _close_hole(self, asset: str, ts: int) -> None:
        k = self.market_key(asset)
        start, kind = self.gap_open.get(k, (None, ""))
        if start is None or ts < start:
            return
        del self.gap_open[k]
        self.holes.setdefault(k, []).append((start, ts))
        self.new_holes.append((k, start, ts, kind))

    def in_hole(self, asset: str, ts: int) -> bool:
        """Whether the recording misses messages of this asset's market at
        exchange time ``ts`` (a hole still open counts from its start)."""
        k = self.market_key(asset)
        op = self.gap_open.get(k)
        if op is not None and ts > op[0]:
            return True
        for a, b in reversed(self.holes.get(k, ())):
            if a < ts <= b:
                return True
            if b < ts - 3_600_000:
                break
        return False

    def drain_new_holes(self) -> list[tuple[str, int, int, str]]:
        out, self.new_holes = self.new_holes, []
        return out

    # ------------------------------------------------------------------ apply
    def apply(self, ev: FeedEvent) -> list[LevelChange]:
        self.watermark = max(self.watermark, ev.ts)
        k = self.market_key(ev.asset)
        self._prev_wm = self.market_wm.get(k, 0)
        if not (isinstance(ev, BookSnapshot) and not ev.epoch):
            if ev.ts > self.market_wm.get(k, 0):
                self.market_wm[k] = ev.ts
        if isinstance(ev, BookSnapshot):
            last_epoch, last_seq = self.last_seq.get(ev.asset, (None, None))
            if ev.epoch is not None and ev.epoch == last_epoch and last_seq is not None and (ev.seq or 0) < last_seq:
                return []  # an older book than what we already applied
            self._close_hole(ev.asset, ev.ts)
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
        start = self._prev_wm or ts
        if seq is None or epoch is None:
            if last_epoch is not None:
                self.gaps.append((asset, ts))
                self._open_hole(asset, start, "seq")
            return True
        if last_epoch is None:  # cursor unsequenced (after the subscribe snapshot): adopt
            self.last_seq[asset] = (epoch, seq)
            return True
        if epoch != last_epoch:
            self.gaps.append((asset, ts))
            self._open_hole(asset, start, "seq")
            self.last_seq[asset] = (epoch, seq)
            return True
        if seq <= last_seq:
            return False
        if seq > last_seq + 1:
            self.gaps.append((asset, ts))
            self._open_hole(asset, start, "seq")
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
        got = self._side.get((asset, side))
        if got is None:
            got = self._side[(asset, side)] = ([], [])
        i = bisect.bisect_right(got[0], ts)
        got[0].insert(i, ts)
        got[1].insert(i, (price_u, ch))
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

    PRINT_DEDUP_MS = 5

    def _apply_trade(self, ev: TradePrint) -> None:
        lst = self.trades.setdefault(ev.asset, [])
        tsl = self._trade_ts.setdefault(ev.asset, [])
        i = bisect.bisect_right(tsl, ev.ts)
        lst.insert(i, ev)
        tsl.insert(i, ev.ts)
        left = ev.size_u
        if ev.side in (BID, ASK) and not self._seen_print(ev):
            # The print is the earliest evidence of the trade: the after-trade
            # book is typically stamped ~100 ms later (measured 13 Dec). Take the
            # shares off the level now, on this token and on the mirrored level
            # of the other token, so a bot matching in between cannot get them.
            hit = ASK if ev.side == BID else BID  # a BUY taker takes the asks
            left = self._take(ev.asset, hit, ev.price_u, ev.ts, ev.ingest, ev.size_u)
            if self.canon is not None and self.canon.enabled:
                sib = self.canon.sibling(ev.asset)
                if sib:
                    self._take(sib, ASK if hit == BID else BID, 1_000_000 - ev.price_u, ev.ts, ev.ingest, ev.size_u)
        if left <= 0:
            return
        pt = _PendingTrade(ev.ts, ev.price_u, left, ev)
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

    def _seen_print(self, ev: TradePrint) -> bool:
        """True if the same trade was already applied from the other token's
        print (if the exchange prints both sides)."""
        hit = ASK if ev.side == BID else BID
        key = self.canon.key(ev.asset, hit, ev.price_u) if self.canon is not None else (ev.asset, hit, ev.price_u)
        lst = self._applied_prints.setdefault(key, [])
        for ts, size in lst:
            if size == ev.size_u and abs(ts - ev.ts) <= self.PRINT_DEDUP_MS:
                return True
        lst.append((ev.ts, ev.size_u))
        if len(lst) > 64:
            del lst[:32]
        return False

    def _take(self, asset: str, side: str, price_u: int, ts: int, ingest: int, size_u: int) -> int:
        """Remove traded size from a level at ``ts``; returns what was not there."""
        lv = self.levels.get((asset, side, price_u))
        if lv is None:
            return size_u
        before = lv.size_at(ts)
        take = min(before, size_u)
        if take <= 0:
            return size_u
        lv.append(LevelChange(ts=ts, ingest=ingest, size_after=before - take, delta=-take, trade_part=take))
        return size_u - take

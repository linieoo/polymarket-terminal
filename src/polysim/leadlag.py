"""Who is faster: how soon the Polymarket book reacts to a BTC jump.

    polysim-leadlag data/raw/market-20261215-03.jsonl.gz --prices data/prices/prices-20261215-0{2,3}.jsonl.gz

A jump is a move of at least ``--jump-usd`` within ``--within-ms`` on one
exchange's trade prints (Binance by default), at least ``--quiet-ms`` after
the previous jump. For every 5m window in play at that moment (``--min-left-s``
both from its start and its end, Up book spread at most 0.03) it measures, on
exchange timestamps:

- ``book``: when the Up mid first moved one tick (0.01) the jump's way,
  from its value when the jump began;
- ``chainlink_obs`` / ``chainlink_recv``: when the first Chainlink price that
  moved ``--chainlink-frac`` of the jump the same way was observed, and when we
  received it (Gravia);
- ``exchange_recv``: when we received the jump's trade print.

All delays are from the jump's trade time. The same book measure at random
moments (random direction) gives the chance level. A book that moves well
before our Chainlink price arrives means others trade on the exchanges (or a
faster Chainlink feed), and a bot that waits for our Chainlink price is late.
"""

from __future__ import annotations

import argparse
import bisect
import json
import random
from collections import defaultdict
from pathlib import Path

from .events import BID, BookSnapshot, LevelUpdate
from .fastjson import loads
from .feed import parse_data, read_records
from .prices import parse_price

TICK_U = 10_000  # 0.01


class _Top:
    """Best bid and ask of one token's book, kept incrementally."""

    __slots__ = ("bids", "asks", "bb", "ba")

    def __init__(self) -> None:
        self.bids: dict[int, int] = {}
        self.asks: dict[int, int] = {}
        self.bb: int | None = None
        self.ba: int | None = None

    def snapshot(self, bids, asks) -> None:
        self.bids = {p: s for p, s in bids if s > 0}
        self.asks = {p: s for p, s in asks if s > 0}
        self.bb = max(self.bids) if self.bids else None
        self.ba = min(self.asks) if self.asks else None

    def level(self, is_bid: bool, p: int, s: int) -> None:
        side = self.bids if is_bid else self.asks
        if s > 0:
            side[p] = s
            if is_bid:
                if self.bb is None or p > self.bb:
                    self.bb = p
            elif self.ba is None or p < self.ba:
                self.ba = p
        else:
            side.pop(p, None)
            if is_bid and p == self.bb:
                self.bb = max(self.bids) if self.bids else None
            elif not is_bid and p == self.ba:
                self.ba = min(self.asks) if self.asks else None


def _pct(xs: list[float], qs=(0.1, 0.25, 0.5, 0.75, 0.9)) -> dict:
    if not xs:
        return {"n": 0}
    s = sorted(xs)
    return {"n": len(s), **{f"p{int(q * 100)}": round(s[min(len(s) - 1, int(q * len(s)))]) for q in qs}}


def load_mids(paths) -> tuple[dict[str, list], dict[str, tuple[int, int]]]:
    """Per Up token of a 5m window: [(exchange ts, mid_u, spread_u)] at every
    change of the top of book; and token -> (window start s, end s)."""
    tops: dict[str, _Top] = {}
    up_of: dict[str, tuple[int, int]] = {}
    series: dict[str, list] = defaultdict(list)
    last: dict[str, tuple] = {}
    for rec in read_records(paths):
        if rec.get("ctl") == "market":
            m = rec.get("market") or {}
            slug = rec.get("slug") or m.get("slug", "")
            head, _, start = slug.rpartition("-")
            if not head.endswith("-5m") or not start.isdigit():
                continue
            ids, outs = m.get("clobTokenIds"), m.get("outcomes")
            ids = json.loads(ids) if isinstance(ids, str) else (ids or [])
            outs = json.loads(outs) if isinstance(outs, str) else (outs or [])
            for tok, name in zip(ids, outs):
                if name == "Up":
                    up_of[tok] = (int(start), int(start) + 300)
            continue
        raw = rec.get("raw")
        if not raw or raw in ("PING", "PONG"):
            continue
        try:
            data = loads(raw)
        except ValueError:
            continue
        touched: dict[str, int] = {}
        for ev in parse_data(data):
            if ev.asset not in up_of:
                continue
            t = tops.get(ev.asset)
            if t is None:
                t = tops[ev.asset] = _Top()
            if isinstance(ev, BookSnapshot):
                t.snapshot(ev.bids, ev.asks)
            elif isinstance(ev, LevelUpdate):
                t.level(ev.side == BID, ev.price_u, ev.size_u)
            else:
                continue
            touched[ev.asset] = ev.ts
        for tok, ts in touched.items():  # the top once the whole message is applied
            t = tops[tok]
            if t.bb is None or t.ba is None:
                continue
            top = (t.bb + t.ba, t.ba - t.bb)  # mid x2 keeps it integral
            if last.get(tok) != top:
                last[tok] = top
                series[tok].append((ts, top[0] // 2, top[1]))
    for s in series.values():
        s.sort(key=lambda x: x[0])
    return series, up_of


def load_prices(paths) -> dict[str, list]:
    """Per source: [(source ts, receive ms, price)] in source time order."""
    out: dict[str, list] = defaultdict(list)
    for rec in read_records(paths):
        src, raw = rec.get("src"), rec.get("raw")
        if not src or not raw or src == "gamma":
            continue
        for tk in parse_price(src, raw, rec.get("recv_ns", 0)):
            out[tk.source].append((tk.ts, tk.recv_ns // 1_000_000, float(tk.price)))
    for v in out.values():
        v.sort(key=lambda x: x[0])
    return out


def find_jumps(ticks: list, jump_usd: float, within_ms: int, quiet_ms: int) -> list[tuple[int, int, int, float]]:
    """(start ts, jump ts, receive ms of the jump print, signed move)."""
    out = []
    j = 0
    last_jump = -10 ** 15
    for i, (ts, recv, px) in enumerate(ticks):
        while ticks[j][0] < ts - within_ms:
            j += 1
        lo = min(range(j, i + 1), key=lambda k: ticks[k][2])
        hi = max(range(j, i + 1), key=lambda k: ticks[k][2])
        if ts - last_jump < quiet_ms:
            continue
        if px - ticks[lo][2] >= jump_usd and lo < i:
            out.append((ticks[lo][0], ts, recv, px - ticks[lo][2]))
            last_jump = ts
        elif ticks[hi][2] - px >= jump_usd and hi < i:
            out.append((ticks[hi][0], ts, recv, px - ticks[hi][2]))
            last_jump = ts
    return out


def book_response(mids: list, ts_list: list, t_start: int, t_jump: int, direction: int, horizon_ms: int = 5000,
                  max_spread_u: int = 30_000) -> int | None | str:
    """ms from ``t_jump`` until the mid moved one tick ``direction`` from its
    value at ``t_start``; None if not within the horizon; "skip" when the
    book was not usable at the start (``ts_list``: the mids' timestamps)."""
    k = bisect.bisect_right(ts_list, t_start) - 1
    if k < 0:
        return "skip"
    _, m0, spread = mids[k]
    if spread > max_spread_u:
        return "skip"
    for i in range(k + 1, len(mids)):
        ts, mid, _ = mids[i]
        if ts > t_jump + horizon_ms:
            return None
        if (mid - m0) * direction >= TICK_U:
            return ts - t_jump
    return None


def first_move(ticks: list, t_start: int, direction: int, need: float, horizon_ms: int = 10_000):
    """(source ts, receive ms) of the first print ``need`` away from the price at ``t_start``."""
    k = bisect.bisect_right(ticks, (t_start, float("inf"), float("inf"))) - 1
    if k < 0:
        return None
    p0 = ticks[k][2]
    for i in range(k + 1, len(ticks)):
        ts, recv, px = ticks[i]
        if ts > t_start + horizon_ms:
            return None
        if (px - p0) * direction >= need:
            return ts, recv
    return None


def analyse(mids: dict, up_of: dict, prices: dict, lead_src: str = "binance", jump_usd: float = 20.0,
            within_ms: int = 1000, quiet_ms: int = 10_000, min_left_s: int = 30, chainlink_frac: float = 0.5,
            seed: int = 1) -> dict:
    ticks = prices.get(lead_src) or []
    jumps = find_jumps(ticks, jump_usd, within_ms, quiet_ms) if ticks else []
    cl = prices.get("chainlink") or []
    book, chance, cl_obs, cl_recv, ex_recv = [], [], [], [], []
    rng = random.Random(seed)
    tss = {tok: [m[0] for m in ms] for tok, ms in mids.items()}

    def live(t_ms: int):
        return [tok for tok, (s, e) in up_of.items()
                if s * 1000 + min_left_s * 1000 <= t_ms <= e * 1000 - min_left_s * 1000 and tok in mids]

    used = 0
    for t_start, t_jump, recv, move in jumps:
        d = 1 if move > 0 else -1
        toks = live(t_jump)
        if not toks:
            continue
        used += 1
        ex_recv.append(recv - t_jump)
        for tok in toks:
            r = book_response(mids[tok], tss[tok], t_start, t_jump, d)
            if r != "skip":
                book.append(r)
        if cl:
            fm = first_move(cl, t_start, d, abs(move) * chainlink_frac)
            if fm:
                cl_obs.append(fm[0] - t_jump)
                cl_recv.append(fm[1] - t_jump)
        # chance level: same measure at a random moment of the same hour, random direction
        lo, hi = ticks[0][0], ticks[-1][0]
        for _ in range(3):
            t = rng.randint(lo, hi)
            if any(abs(t - j[1]) < quiet_ms for j in jumps):
                continue
            for tok in live(t):
                r = book_response(mids[tok], tss[tok], t - (t_jump - t_start), t, rng.choice((1, -1)))
                if r != "skip":
                    chance.append(r)

    def within(xs, cut):
        return round(sum(1 for x in xs if x is not None and x <= cut) / len(xs), 3) if xs else None

    cuts = (0, 100, 250, 500, 1000, 2000, 5000)
    return {
        "lead_source": lead_src, "jump_usd": jump_usd, "within_ms": within_ms,
        "jumps": len(jumps), "jumps_with_live_window": used,
        "book_moved_by": {f"{c}ms": within(book, c) for c in cuts},
        "chance_moved_by": {f"{c}ms": within(chance, c) for c in cuts},
        "book_delay_ms": _pct([x for x in book if x is not None]),
        "book_samples": len(book), "chance_samples": len(chance),
        "chainlink_observed_delay_ms": _pct(cl_obs),
        "chainlink_received_delay_ms": _pct(cl_recv),
        "lead_print_received_delay_ms": _pct(ex_recv),
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="How soon the Polymarket book reacts to BTC jumps")
    ap.add_argument("market", nargs="+", help="market recording file(s) of the hour(s)")
    ap.add_argument("--prices", nargs="+", required=True, help="price recording files covering the same time")
    ap.add_argument("--lead", default="binance", help="exchange whose prints define jumps (binance, coinbase)")
    ap.add_argument("--jump-usd", type=float, default=20.0)
    ap.add_argument("--within-ms", type=int, default=1000)
    ap.add_argument("--quiet-ms", type=int, default=10_000)
    ap.add_argument("--min-left-s", type=int, default=30)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    mids, up_of = load_mids(args.market)
    prices = load_prices(args.prices)
    out = {}
    for j in (args.jump_usd, args.jump_usd * 2):
        out[f"jump_{j:g}"] = analyse(mids, up_of, prices, args.lead, j, args.within_ms, args.quiet_ms, args.min_left_s)
    text = json.dumps(out, indent=1)
    print(text)
    if args.json:
        Path(args.json).write_text(text)


if __name__ == "__main__":
    main()

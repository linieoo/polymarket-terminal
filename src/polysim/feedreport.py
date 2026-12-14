"""Measure the recorded feed before trusting the simulator on it.

    polysim-feed-report data/raw/market-20261213-11.jsonl.gz [more files]

Answers, from real data:
- feed lag: host receive time minus exchange timestamp (median, p95, p99);
- do trades print on both outcome tokens (Up at p and Down at 1-p, same size)?
- how long after a trade print the next full ``book`` for that token arrives
  (NEX sends one after every trade), by exchange and by host time;
- sequence gaps, duplicate seqs, new epochs, unsequenced updates;
- exchange timestamps going backwards within a token;
- reconnects and resyncs logged by the recorder.
"""

from __future__ import annotations

import argparse
import bisect
import json
from collections import Counter, defaultdict
from pathlib import Path

from .feed import parse_raw, read_records
from .events import BookSnapshot, LevelUpdate, TradePrint
from .units import MICRO, from_u


def _pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    i = min(len(xs) - 1, max(0, round(q * (len(xs) - 1))))
    return round(xs[i], 1)


def _dist(xs: list[float]) -> dict:
    return {"n": len(xs), "p50": _pct(xs, 0.5), "p95": _pct(xs, 0.95), "p99": _pct(xs, 0.99),
            "max": round(max(xs), 1) if xs else None}


class _Hist:
    """1 ms histogram: an hour of the NEX feed has ~10M events, too many to keep
    as a list of floats on a laptop that is also recording."""

    def __init__(self) -> None:
        self.c: Counter[int] = Counter()
        self.n = 0
        self.max: float | None = None

    def add(self, x: float) -> None:
        self.c[round(x)] += 1
        self.n += 1
        if self.max is None or x > self.max:
            self.max = x

    def over(self, limit: float) -> int:
        return sum(v for k, v in self.c.items() if k > limit)

    def dist(self) -> dict:
        out: dict = {"n": self.n}
        keys = sorted(self.c)
        for name, q in (("p50", 0.5), ("p95", 0.95), ("p99", 0.99)):
            if not self.n:
                out[name] = None
                continue
            want, acc = q * (self.n - 1), 0
            for k in keys:
                acc += self.c[k]
                if acc > want:
                    out[name] = float(k)
                    break
        out["max"] = round(self.max, 1) if self.max is not None else None
        return out


def feed_report(paths: list[str] | list[Path], pair_window_ms: int = 5) -> dict:
    sibling: dict[str, str] = {}
    markets: dict[str, str] = {}
    types: Counter[str] = Counter()
    ctl: Counter[str] = Counter()
    lag_ms = _Hist()
    lag_by_type: dict[str, _Hist] = defaultdict(_Hist)
    backwards = 0
    last_ts: dict[str, int] = {}
    wm = 0  # newest exchange ts seen on any token (the simulator's watermark)
    behind = _Hist()  # how far behind the watermark late events arrive
    # The same, against the newest ts on the event's own market (both tokens):
    # if lateness is mostly between markets, a per-market watermark fixes it.
    mkt_wm: dict[str, int] = {}
    behind_mkt = _Hist()
    behind_mkt_by_type: dict[str, _Hist] = defaultdict(_Hist)
    seq: dict[str, tuple[str, int]] = {}
    seq_stats: Counter[str] = Counter()
    gap_sizes = _Hist()  # missed seq numbers per gap
    trades: dict[str, list[tuple[int, int, int, int]]] = defaultdict(list)  # asset -> (ts, price, size, recv_ns)
    books: dict[str, list[tuple[int, int]]] = defaultdict(list)  # asset -> (ts, recv_ns)
    n = 0
    n_events = 0

    for rec in read_records(paths):
        if "ctl" in rec:
            ctl[rec["ctl"]] += 1
            if rec["ctl"] == "market":
                m = rec.get("market") or {}
                ids = m.get("clobTokenIds")
                ids = json.loads(ids) if isinstance(ids, str) else (ids or [])
                if len(ids) == 2:
                    sibling[ids[0]], sibling[ids[1]] = ids[1], ids[0]
                for a in ids:
                    markets[a] = rec.get("slug", "")
            continue
        raw = rec.get("raw")
        if raw is None:
            continue
        n += 1
        recv_ns = rec.get("recv_ns", 0)
        try:
            data = json.loads(raw) if raw not in ("PONG", "PING") else []
        except ValueError:
            continue
        for m in data if isinstance(data, list) else [data]:
            if isinstance(m, dict):
                types[m.get("event_type", "?")] += 1
        evs = parse_raw(raw, recv_ns, n)
        # NEX: is one (epoch, seq) shared by the Up and Down entries of a change?
        in_frame = {(e.asset, e.epoch, e.seq) for e in evs if isinstance(e, LevelUpdate) and e.epoch}
        for a, ep, sq in in_frame:
            if (sibling.get(a, ""), ep, sq) in in_frame:
                seq_stats["same_seq_as_other_token_in_frame"] += 1
        for ev in evs:
            n_events += 1
            if ev.ts and recv_ns:
                lag_ms.add(recv_ns / 1e6 - ev.ts)
                lag_by_type[type(ev).__name__].add(recv_ns / 1e6 - ev.ts)
            if ev.ts < last_ts.get(ev.asset, 0):
                backwards += 1
            if ev.ts < wm:
                behind.add(wm - ev.ts)
            wm = max(wm, ev.ts)
            mk = markets.get(ev.asset) or ev.asset
            mw = mkt_wm.get(mk, 0)
            if ev.ts < mw:
                behind_mkt.add(mw - ev.ts)
                behind_mkt_by_type[type(ev).__name__].add(mw - ev.ts)
            mkt_wm[mk] = max(mw, ev.ts)
            last_ts[ev.asset] = max(ev.ts, last_ts.get(ev.asset, 0))
            if isinstance(ev, TradePrint):
                trades[ev.asset].append((ev.ts, ev.price_u, ev.size_u, recv_ns))
            elif isinstance(ev, BookSnapshot):
                books[ev.asset].append((ev.ts, recv_ns))
                if ev.epoch:
                    seq[ev.asset] = (ev.epoch, ev.seq or 0)
                else:
                    seq.pop(ev.asset, None)
                    seq_stats["unsequenced_books"] += 1
            elif isinstance(ev, LevelUpdate):
                if not ev.epoch:
                    seq_stats["unsequenced_updates"] += 1
                    continue
                cur = seq.get(ev.asset)
                if cur is None:
                    seq[ev.asset] = (ev.epoch, ev.seq)
                elif cur[0] != ev.epoch:
                    seq_stats["new_epoch"] += 1
                    seq[ev.asset] = (ev.epoch, ev.seq)
                elif ev.seq <= cur[1]:
                    seq_stats["duplicate"] += 1
                else:
                    if ev.seq > cur[1] + 1:
                        seq_stats["gaps"] += 1
                        gap_sizes.add(ev.seq - cur[1] - 1)
                    seq_stats["applied"] += 1
                    seq[ev.asset] = (ev.epoch, ev.seq)

    # trades on both tokens?
    paired = total = 0
    for a, lst in trades.items():
        sib = trades.get(sibling.get(a, ""), [])
        sib_ts = [t[0] for t in sib]
        for ts, p, size, _ in lst:
            total += 1
            i = bisect.bisect_left(sib_ts, ts - pair_window_ms)
            while i < len(sib) and sib[i][0] <= ts + pair_window_ms:
                if sib[i][2] == size and abs(sib[i][1] - (MICRO - p)) <= 10_000:
                    paired += 1
                    break
                i += 1

    # trade print -> next book on the same token
    book_after_exch: list[float] = []
    book_after_host: list[float] = []
    no_book = 0
    for a, lst in trades.items():
        bl = books.get(a, [])
        bts = [b[0] for b in bl]
        for ts, _p, _s, recv_ns in lst:
            i = bisect.bisect_left(bts, ts)
            if i < len(bl) and bl[i][0] - ts <= 2000:
                book_after_exch.append(bl[i][0] - ts)
                if recv_ns and bl[i][1]:
                    book_after_host.append((bl[i][1] - recv_ns) / 1e6)
            else:
                no_book += 1

    return {
        "files": [str(p) for p in paths],
        "frames": n,
        "messages_by_type": dict(types),
        "recorder_control_lines": dict(ctl),
        "tokens_seen": len(last_ts),
        "markets": sorted(set(markets.values())),
        "feed_lag_ms": lag_ms.dist(),
        "feed_lag_ms_by_type": {k: v.dist() for k, v in sorted(lag_by_type.items())},
        "timestamps_backwards": backwards,
        # An event older than the watermark by more than resolve_guard_ms arrives
        # after the simulator may already have decided an order that it affects.
        "behind_watermark_ms": {**behind.dist(), "events_total": n_events,
                                "over_250ms": behind.over(250),
                                "over_1000ms": behind.over(1000)},
        "behind_own_market_ms": {**behind_mkt.dist(), "over_250ms": behind_mkt.over(250),
                                 "over_1000ms": behind_mkt.over(1000),
                                 "by_type": {k: {**v.dist(), "over_250ms": v.over(250)}
                                             for k, v in sorted(behind_mkt_by_type.items())}},
        "sequencing": {**seq_stats, "missed_per_gap": gap_sizes.dist()},
        "trade_prints": total,
        "trades_printed_on_both_tokens": {"paired": paired, "share": round(paired / total, 3) if total else None,
                                          "window_ms": pair_window_ms},
        "book_after_trade": {"exchange_ms": _dist(book_after_exch), "host_ms": _dist(book_after_host),
                             "trades_without_book_within_2s": no_book},
        "trade_volume_shares": str(sum(from_u(t[2]) for lst in trades.values() for t in lst)),
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Measure a recorded Polymarket market feed")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--pair-window-ms", type=int, default=5)
    args = ap.parse_args(argv)
    print(json.dumps(feed_report(args.files, args.pair_window_ms), indent=2))


if __name__ == "__main__":
    main()

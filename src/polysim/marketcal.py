"""Is the crowd's price biased? Calibration of the BTC Up/Down books.

    polysim-marketcal data/raw/market-20261214-*.jsonl.gz --rows mac.jsonl
    polysim-marketcal --from-rows mac.jsonl vps.jsonl

For every window that resolved in the recording, the Up book's best bid and
ask at fixed times before the end (``CHECKPOINTS``) and the winner. Each
sample gives two trades a taker could have made: buy Up at the Up ask, or buy
Down at 1 - Up bid (the books mirror each other). Binned by the price paid:
how often that side won, and the result per share after the taker fee
(0.05 * p * (1 - p)). A bin that wins more often than its price plus fee is a
bias a slow bot could use (for example favourites near the close); none says
the price is fair at that level. Books wider than ``--max-spread`` are left
out (counted). Rows can be saved and merged across machines.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from .events import BID, BookSnapshot, LevelUpdate, MarketResolved
from .fastjson import loads
from .feed import parse_data, read_records
from .leadlag import _Top

CHECKPOINTS = (600, 300, 240, 180, 120, 90, 60, 30, 15, 5)  # seconds before the end
SERIES_S = {"5m": 300, "15m": 900}
FEE_RATE = 0.05


def collect(paths) -> list[dict]:
    """One row per (window, checkpoint) with the Up book's top then and the winner."""
    tops: dict[str, _Top] = {}
    up_of: dict[str, tuple[str, int, int]] = {}  # Up token -> (series, start s, end s)
    down_of: dict[str, str] = {}  # Down token -> Up token
    due: dict[str, list[int]] = {}  # Up token -> checkpoint times (ms) still to take
    taken: dict[str, dict[int, tuple]] = defaultdict(dict)
    winner: dict[str, str] = {}

    def take_until(tok: str, ts: int) -> None:
        """Record the top as it stood before ``ts`` for checkpoints passed."""
        lst = due.get(tok)
        t = tops.get(tok)
        while lst and lst[0] <= ts:
            c = lst.pop(0)
            if t is not None and t.bb is not None and t.ba is not None:
                taken[tok][c] = (t.bb, t.ba)

    for rec in read_records(paths):
        if rec.get("ctl") == "market":
            m = rec.get("market") or {}
            slug = rec.get("slug") or m.get("slug", "")
            head, _, start = slug.rpartition("-")
            series = head.rsplit("-", 1)[-1]
            if series not in SERIES_S or not start.isdigit():
                continue
            ids, outs = m.get("clobTokenIds"), m.get("outcomes")
            ids = json.loads(ids) if isinstance(ids, str) else (ids or [])
            outs = json.loads(outs) if isinstance(outs, str) else (outs or [])
            names = dict(zip(outs, ids))
            up, down = names.get("Up"), names.get("Down")
            if not up or not down or up in up_of:
                continue
            s0 = int(start)
            end = s0 + SERIES_S[series]
            up_of[up] = (series, s0, end)
            down_of[down] = up
            due[up] = sorted((end - c) * 1000 for c in CHECKPOINTS if c <= SERIES_S[series] - 10)
            continue
        raw = rec.get("raw")
        if not raw or raw in ("PING", "PONG"):
            continue
        try:
            data = loads(raw)
        except ValueError:
            continue
        for ev in parse_data(data):
            if isinstance(ev, MarketResolved):
                w = ev.winning_asset
                up = w if w in up_of else down_of.get(w)
                if up is not None:
                    winner[up] = "Up" if up == w else "Down"
                    take_until(up, up_of[up][2] * 1000)  # a book quiet until the end still counts
                continue
            if ev.asset not in up_of:
                continue
            take_until(ev.asset, ev.ts)  # the book before this change is the one at the checkpoint
            t = tops.get(ev.asset)
            if t is None:
                t = tops[ev.asset] = _Top()
            if isinstance(ev, BookSnapshot):
                t.snapshot(ev.bids, ev.asks)
            elif isinstance(ev, LevelUpdate):
                t.level(ev.side == BID, ev.price_u, ev.size_u)
    rows = []
    for tok, won in winner.items():
        series, s0, end = up_of[tok]
        for c_ms, (bb, ba) in sorted(taken[tok].items()):
            rows.append({"series": series, "start": s0, "secs_left": end - c_ms // 1000,
                         "up_bid": bb / 1e6, "up_ask": ba / 1e6, "winner": won})
    return rows


def _bin(p: float) -> str:
    edges = (0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0001)
    for lo, hi in zip(edges, edges[1:]):
        if lo <= p < hi:
            return f"{lo:.2f}-{min(hi, 1.0):.2f}"
    return "?"


def table(rows: list[dict], max_spread: float = 0.05) -> dict:
    """Per series and seconds-left group, per price bin: trades, mean price,
    win rate (+- 1 s.e.), P&L per share after fee, and windows."""
    groups = {"5-15s": (5, 15), "30-60s": (30, 60), "90-180s": (90, 180), "240-600s": (240, 600)}
    out: dict = {"samples": 0, "duplicates": 0, "wide_skipped": 0}
    acc: dict = defaultdict(lambda: {"n": 0, "p": 0.0, "won": 0, "pnl": 0.0, "windows": set()})
    ranges: dict = defaultdict(list)  # (series, group, range, side) -> [pnl per share]
    seen = set()
    for r in rows:
        key = (r["series"], r["start"], r["secs_left"])
        if key in seen:  # the same window from two recordings (merged rows)
            out["duplicates"] += 1
            continue
        seen.add(key)
        out["samples"] += 1
        if r["up_ask"] - r["up_bid"] > max_spread + 1e-9:
            out["wide_skipped"] += 1
            continue
        g = next((k for k, (lo, hi) in groups.items() if lo <= r["secs_left"] <= hi), None)
        if g is None:
            continue
        for side, p, won in (("Up", r["up_ask"], r["winner"] == "Up"),
                             ("Down", round(1.0 - r["up_bid"], 6), r["winner"] == "Down")):
            pnl = (1.0 if won else 0.0) - p - FEE_RATE * p * (1 - p)
            a = acc[(r["series"], g, _bin(p))]
            a["n"] += 1
            a["p"] += p
            a["won"] += won
            a["pnl"] += pnl
            a["windows"].add(r["start"])
            rng = "favourite 0.50-0.90" if 0.5 <= p < 0.9 else "underdog 0.10-0.50" if 0.1 <= p < 0.5 else None
            if rng:
                ranges[(r["series"], g, rng, side)].append(pnl)
                ranges[(r["series"], g, rng, "both")].append(pnl)
    res: dict = defaultdict(dict)
    for (series, g, b), a in sorted(acc.items()):
        n = a["n"]
        wr = a["won"] / n
        res[f"{series} {g}"][b] = {"n": n, "windows": len(a["windows"]), "mean_price": round(a["p"] / n, 3),
                                    "win_rate": round(wr, 3), "se": round(math.sqrt(max(wr * (1 - wr), 1e-9) / n), 3),
                                    "pnl_per_share": round(a["pnl"] / n, 4)}
    out["bins"] = res
    summ: dict = defaultdict(dict)
    for (series, g, rng, side), xs in sorted(ranges.items()):
        n = len(xs)
        mean = sum(xs) / n
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / max(1, n - 1))
        summ[f"{series} {g}"][f"{rng} {side}"] = {"n": n, "pnl_per_share": round(mean, 4),
                                                   "se": round(sd / math.sqrt(n), 4)}
    out["ranges"] = summ  # Up and Down apart: a drift of BTC over the sample would show as a difference
    return out


def text(t: dict) -> str:
    lines = [f"samples {t['samples']} (duplicates dropped {t['duplicates']}), wide books left out {t['wide_skipped']}"]
    for grp, rs in t.get("ranges", {}).items():
        lines.append(f"\n{grp} pooled (pnl/share +- se, n)")
        for k, v in rs.items():
            lines.append(f"  {k:<28} {v['pnl_per_share']:+.4f} +- {v['se']:.4f}  n {v['n']}")
    for grp, bins in t["bins"].items():
        lines.append(f"\n{grp}\n  price bin     n  windows  price   won   +-se   pnl/share")
        for b, v in bins.items():
            lines.append(f"  {b:<11} {v['n']:>4} {v['windows']:>7}  {v['mean_price']:.3f}  {v['win_rate']:.3f}"
                         f"  {v['se']:.3f}  {v['pnl_per_share']:+.4f}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Calibration of the BTC Up/Down books (bias of the crowd's price)")
    ap.add_argument("market", nargs="*", help="market recording files")
    ap.add_argument("--rows", default=None, help="save the samples here (JSONL), to merge later")
    ap.add_argument("--from-rows", nargs="*", default=[], help="read saved samples instead of recordings")
    ap.add_argument("--max-spread", type=float, default=0.05)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    rows = collect(args.market) if args.market else []
    for p in args.from_rows:
        rows += [json.loads(line) for line in Path(p).read_text().splitlines() if line.strip()]
    if args.rows:
        Path(args.rows).write_text("".join(json.dumps(r) + "\n" for r in rows))
    t = table(rows, args.max_spread)
    print(text(t))
    if args.json:
        Path(args.json).write_text(json.dumps(t, indent=1))


if __name__ == "__main__":
    main()

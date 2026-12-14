"""Which public price tracks the official Chainlink TWAP best?

    polysim-twap-check data/prices/prices-20261214-1*.jsonl.gz data/official/official-20261214.jsonl.gz

For every window with an official price to beat (and final price), computes
a 60-second TWAP from each recorded source (Chainlink spot, Coinbase,
Binance, the mean of the last two) over a few candidate sampling windows,
compares Chainlink's own TWAP feed near that second, and reports the gap to the official
number: its mean (a steady basis the bots learn) and, what matters, its
spread from window to window. The smallest spread wins; the offsets also
hint at how Chainlink lines up its 60 seconds.
"""

from __future__ import annotations

import argparse
import heapq
import json
import math

from .events import PriceTick, WindowInfo
from .feed import read_records
from .prices import parse_price
from .runner import _families
from .strategy.fair import SecondTape

# (label, first second relative to t, last second + 1 relative to t)
VARIANTS = (("[t-59,t+1)", -59, 1), ("[t-60,t)", -60, 0), ("[t-61,t-1)", -61, -1), ("[t-62,t-2)", -62, -2),
            ("[t-63,t-3)", -63, -3), ("[t-30,t)", -30, 0))


def _stats(xs: list[float]) -> dict:
    if not xs:
        return {"n": 0}
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs)) if len(xs) > 1 else 0.0
    dev = sorted(abs(x - m) for x in xs)
    return {"n": len(xs), "mean_gap": round(m, 3), "sd": round(sd, 3),
            "abs_dev_p90": round(dev[min(len(dev) - 1, int(0.9 * len(dev)))], 3)}


def check(paths: list[str]) -> dict:
    tapes: dict[str, SecondTape] = {}
    official: dict[str, dict] = {}
    streams = [read_records(g) for g in _families(paths)]
    for rec in heapq.merge(*streams, key=lambda r: r.get("recv_ns", 0)):
        if "src" not in rec or rec.get("raw") is None:
            continue
        for ev in parse_price(rec["src"], rec["raw"], rec.get("recv_ns", 0)):
            if isinstance(ev, PriceTick):
                try:
                    p = float(ev.price)
                except ValueError:
                    continue
                tapes.setdefault(ev.source, SecondTape(keep_s=10 ** 7)).update(ev.ts, p)
            elif isinstance(ev, WindowInfo):
                o = official.setdefault(ev.asset, {})
                if ev.price_to_beat:
                    o["k"] = float(ev.price_to_beat)
                if ev.final_price:
                    o["final"] = float(ev.final_price)
    sources = sorted(tapes)
    gaps: dict[str, dict[str, list[float]]] = {}
    for slug, o in official.items():
        head, _, start = slug.rpartition("-")
        start_s = int(start)
        end_s = start_s + (900 if head.endswith("15m") else 300)
        for t, val in ((start_s, o.get("k")), (end_s, o.get("final"))):
            if val is None:
                continue
            for src in [x for x in sources if "twap" in x]:  # a TWAP feed itself: compare its value near t
                for off in (-2, -1, 0, 1):
                    tape = tapes[src]
                    if tape.cur_sec is not None and tape.first <= t + off <= tape.cur_sec:
                        v = tape.value(t + off)
                        if v is not None:
                            gaps.setdefault(src, {}).setdefault(f"value at t{off:+d}", []).append(val - v)
            for label, a, b in VARIANTS:
                per = {}
                for src in [x for x in sources if "twap" not in x]:
                    tw = tapes[src].twap(t + a, t + b)
                    if tw is not None:
                        per[src] = tw
                        gaps.setdefault(src, {}).setdefault(label, []).append(val - tw)
                if {"coinbase", "binance"} <= set(per):
                    per = {k: per[k] for k in ("coinbase", "binance")}
                    mean = sum(per.values()) / len(per)
                    gaps.setdefault("mean", {}).setdefault(label, []).append(val - mean)
    out = {"official_numbers": sum(("k" in o) + ("final" in o) for o in official.values()), "by_source": {}}
    for src, by in gaps.items():
        out["by_source"][src] = {label: _stats(xs) for label, xs in by.items()}
    best = min(((st["sd"], src, label) for src, by in out["by_source"].items() for label, st in by.items()
                if st.get("n", 0) >= 5), default=None)
    out["closest"] = {"source": best[1], "variant": best[2], "sd": best[0]} if best else None
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Compare public BTC TWAPs with the official start/final prices")
    ap.add_argument("files", nargs="+", help="price files and official files")
    args = ap.parse_args(argv)
    print(json.dumps(check(args.files), indent=2))


__all__ = ["check", "main"]

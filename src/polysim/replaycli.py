"""Replay recorded hours with bots and print a summary.

    polysim-replay data/raw/market-20261214-12.jsonl.gz \\
        --bot polysim.bots.examples:ProbeTaker --bot polysim.bots.examples:QuoteMaker=maker \\
        --feed-delay-ms 20 --out data/replays/run1.jsonl

``--feed-delay-ms`` models where the bot runs: without it each event reaches
the bots when it was received while recording (the Mac's VPN path); with it,
at exchange time plus that many ms (e.g. a server near London). Telemetry
(orders, answers, fills, race reports) goes to ``--out`` as JSON lines.

Variants: ``--vary a3.edge_min=0.01,0.02,0.04 --vary a3.only_last_s=60,90``
replaces bot ``a3`` by one bot per combination (ids like
``a3[edge_min=0.02,only_last_s=90]``). With ``--isolated`` every bot trades
as if it were the only paper bot, so variants do not take each other's
shares (``SimSettings.isolated_bots``).
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import itertools
import json
import time
from collections import Counter
from decimal import Decimal

from .config import SimSettings
from .engine import SimExchange
from .guard import QUIET_MS, Guard
from .latency import LatencyModel
from .runner import replay_bots
from .telemetry import JsonlSink


class _CountingSink:
    def __init__(self, inner=None) -> None:
        self.inner = inner
        self.counts: Counter = Counter()
        self.by_bot: dict[str, Counter] = {}

    def write(self, rec: dict) -> None:
        if self.inner is not None:
            self.inner.write(rec)
        t = rec.get("type", "?")
        self.counts[t] += 1
        bot = rec.get("bot_id")
        if bot:
            c = self.by_bot.setdefault(bot, Counter())
            c[t] += 1
            if t == "order_reply":
                c["answer:" + (rec["status"] or f"{rec['http_status']} {rec['error'][:40]}")] += 1
            elif t == "race":
                c["race:" + str(rec.get("outcome"))] += 1


def load_bot(spec: str, params: list[str] | None = None):
    """``module:Class[=id]``; ``params`` are ``id.key=value`` strings, passed
    to the bot's constructor as keyword arguments."""
    target, _, bot_id = spec.partition("=")
    mod, _, cls = target.partition(":")
    bot_id = bot_id or cls
    kw = {}
    for item in params or []:
        key, _, value = item.partition("=")
        who, _, name = key.partition(".")
        if who == bot_id and name:
            kw[name] = value
    return bot_id, make_bot(target, kw)


def make_bot(target: str, kw: dict):
    """``module:Class`` built with keyword arguments."""
    mod, _, cls = target.partition(":")
    return getattr(importlib.import_module(mod), cls)(**kw)


def expand_variants(specs: list[str], params: list[str] | None, vary: list[str] | None) -> list[tuple[str, str, dict]]:
    """(``module:Class``, bot id, keyword arguments) per bot after ``--vary``:
    each varied bot becomes one bot per combination of the listed values."""
    axes: dict[str, list[tuple[str, list[str]]]] = {}
    for item in vary or []:
        key, _, values = item.partition("=")
        who, _, name = key.partition(".")
        if not (who and name and values):
            raise SystemExit(f"--vary {item!r}: expected id.key=v1,v2,...")
        axes.setdefault(who, []).append((name, [v for v in values.split(",") if v != ""]))
    out = []
    for spec in specs:
        target, _, bot_id = spec.partition("=")
        bot_id = bot_id or target.partition(":")[2]
        base = {}
        for item in params or []:
            key, _, value = item.partition("=")
            who, _, name = key.partition(".")
            if who == bot_id and name:
                base[name] = value
        if bot_id not in axes:
            out.append((target, bot_id, base))
            continue
        names = [n for n, _ in axes[bot_id]]
        for combo in itertools.product(*(vals for _, vals in axes[bot_id])):
            vid = f"{bot_id}[" + ",".join(f"{n}={v}" for n, v in zip(names, combo)) + "]"
            out.append((target, vid, {**base, **dict(zip(names, combo))}))
    ids = [b for _, b, _ in out]
    if len(set(ids)) != len(ids):
        raise SystemExit(f"duplicate bot ids: {ids}")
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Replay recorded Polymarket feed with bots")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--bot", action="append", default=[], help="module:Class[=id]")
    ap.add_argument("--param", action="append", default=[], help="bot parameter: id.key=value")
    ap.add_argument("--feed-delay-ms", type=int, default=None)
    ap.add_argument("--think-ms", type=int, default=0)
    ap.add_argument("--leg-ms", type=float, default=None, help="fixed one-way order latency (default: model)")
    ap.add_argument("--deposit", default="1000")
    ap.add_argument("--out", default=None)
    ap.add_argument("--prices", nargs="*", default=None, help="price files from polysim-record-prices")
    ap.add_argument("--vary", action="append", default=[], help="bot parameter values to sweep: id.key=v1,v2,...")
    ap.add_argument("--isolated", action="store_true", help="each bot trades as if it were the only paper bot")
    ap.add_argument("--no-guard", action="store_true", help="bots don't notice when trading stops (the paper exchange refuses their orders all the same)")
    ap.add_argument("--no-halts", action="store_true", help="the paper exchange takes orders while nobody can trade, as it did until 1 January 2027")
    args = ap.parse_args(argv)

    bots = {bid: make_bot(target, kw) for target, bid, kw in expand_variants(args.bot, args.param, args.vary)}
    sink = _CountingSink(JsonlSink(args.out) if args.out else None)
    ex = SimExchange(SimSettings(isolated_bots=args.isolated, halt_ms=0 if args.no_halts else QUIET_MS), LatencyModel(fixed_ms=args.leg_ms),
                     sink, mode="replay")
    sink.write({"type": "replay_run", "files": args.files, "prices": args.prices, "bots": args.bot,
                "bot_ids": list(bots), "vary": args.vary, "isolated": args.isolated,
                "params": args.param, "feed_delay_ms": args.feed_delay_ms, "think_ms": args.think_ms,
                "leg_ms": args.leg_ms, "deposit": args.deposit, "started": time.time()})
    t0 = time.monotonic()
    asyncio.run(replay_bots(args.files, bots, ex=ex, deposit=Decimal(args.deposit),
                            feed_delay_ms=args.feed_delay_ms, think_ms=args.think_ms, raise_errors=False,
                            price_paths=args.prices, guard=None if args.no_guard else Guard()))
    wall = time.monotonic() - t0
    if args.out:
        sink.inner.close()
    out = {"files": args.files, "wall_s": round(wall, 1), "records": dict(sink.counts),
           "book_levels_kept": len(ex.hist.levels), "bots": {}}
    for bid in bots:
        acc = ex.account(bid)
        out["bots"][bid] = {"telemetry": dict(sink.by_bot.get(bid, {})), "cash": str(acc.cash),
                            "fees_paid": str(acc.fees_paid),
                            "open_positions_shares": {a[-6:]: str(Decimal(v) / 1_000_000)
                                                      for a, v in acc.positions_u.items() if v},
                            "pnl_vs_deposit": str(acc.cash - Decimal(args.deposit))}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

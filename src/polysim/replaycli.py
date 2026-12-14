"""Replay recorded hours with bots and print a summary.

    polysim-replay data/raw/market-20261214-12.jsonl.gz \\
        --bot polysim.bots.examples:ProbeTaker --bot polysim.bots.examples:QuoteMaker=maker \\
        --feed-delay-ms 20 --out data/replays/run1.jsonl

``--feed-delay-ms`` models where the bot runs: without it each event reaches
the bots when it was received while recording (the Mac's VPN path); with it,
at exchange time plus that many ms (e.g. a server near London). Telemetry
(orders, answers, fills, race reports) goes to ``--out`` as JSON lines.
"""

from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import time
from collections import Counter
from decimal import Decimal

from .config import SimSettings
from .engine import SimExchange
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
                c["answer:" + (rec["status"] or ("400 " + rec["error"][:40]))] += 1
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
    obj = getattr(importlib.import_module(mod), cls)(**kw)
    return bot_id, obj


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
    args = ap.parse_args(argv)

    bots = dict(load_bot(s, args.param) for s in args.bot)
    sink = _CountingSink(JsonlSink(args.out) if args.out else None)
    ex = SimExchange(SimSettings(), LatencyModel(fixed_ms=args.leg_ms), sink, mode="replay")
    sink.write({"type": "replay_run", "files": args.files, "prices": args.prices, "bots": args.bot,
                "params": args.param, "feed_delay_ms": args.feed_delay_ms, "think_ms": args.think_ms,
                "leg_ms": args.leg_ms, "deposit": args.deposit, "started": time.time()})
    t0 = time.monotonic()
    asyncio.run(replay_bots(args.files, bots, ex=ex, deposit=Decimal(args.deposit),
                            feed_delay_ms=args.feed_delay_ms, think_ms=args.think_ms, raise_errors=False,
                            price_paths=args.prices))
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

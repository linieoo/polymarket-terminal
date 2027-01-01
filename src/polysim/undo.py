"""Takes back paper trades that could not have happened: ``python -m polysim.undo TELEMETRY FROM_MS TO_MS WHY [--write]``.

On 31 December 2026 nobody could trade on Polymarket for a quarter of an hour, and on paper the bots went on buying
(docs/stops.md). What they wrote stays as it is. Every bot gets new rows at the end of its telemetry that put its money
and its shares where they would be without the trades between FROM_MS and TO_MS:

- ``fill`` with the source ``void``: the opposite of a trade whose market is still open, at the same price, fee included;
- ``correction``: the dollars that markets decided or sold since then had made or lost with such trades, and the reason.

Only for a service that is stopped: it reads the rows when it starts. Without ``--write`` it only says what it would do.
A trade that was taken back already is left alone."""
from __future__ import annotations

import argparse
import json
import os
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .carry import rows

CRUMB = 0.01  # shares: less is nothing


@dataclass(slots=True)
class Held:
    """One bot's shares of one outcome."""

    has: float = 0.0
    would: float = 0.0  # without the unreal trades
    usd: float = 0.0  # dollars it would have more without them
    trades: list = field(default_factory=list)  # the unreal ones


def undo(found: Iterable[dict], frm: int, to: int, why: str, now: int) -> list[dict]:
    """The rows that take back the trades from ``frm`` to ``to``, given the bots' rows in order."""
    held: dict[tuple[str, str], Held] = defaultdict(Held)
    over: dict[str, list[Held]] = defaultdict(list)  # bot -> what it had in markets that are decided
    last, back = 0, set()
    for r in found:
        kind, key = r["type"], (r.get("bot_id"), r.get("asset"))
        back.update((r["bot_id"], x) for x in r.get("undoes") or ())
        if kind == "fill":
            last = max(last, int(r["trade_id"].rsplit("-", 1)[-1]))
            x, size, buy = held[key], r["size_u"] / 1e6, r["side"] == "BUY"
            cash = r["price_u"] * size / 1e6 * (-1 if buy else 1) - float(r.get("fee") or 0)
            if frm <= r["ts"] <= to:
                x.trades.append(r)
                real = 0.0
            else:
                real = size if buy else min(size, max(x.would, 0.0))  # what it would not have had it can't have sold
            x.has += size if buy else -size
            x.would += real if buy else -real
            x.usd += cash * (real / size - 1)
        elif kind == "settlement" and key in held:
            x = held.pop(key)
            x.usd += (x.would - x.has) * bool(r["winner"])
            over[key[0]].append(x)
    out, usd, done = [], defaultdict(float), defaultdict(list)
    for bot, xs in over.items():
        for x in xs:
            if x.trades and (bot, x.trades[0]["order_id"]) not in back:
                usd[bot] += x.usd
                done[bot] += [t["order_id"] for t in x.trades]
    for (bot, asset), x in held.items():
        if not x.trades or (bot, x.trades[0]["order_id"]) in back:
            continue
        for t in x.trades:
            buy, size = t["side"] == "BUY", t["size_u"] / 1e6
            move = min(size, x.has - x.would if buy else x.would - x.has)
            if move < CRUMB:
                continue
            last += 1
            price = round(t["price_u"] + float(t.get("fee") or 0) / size * 1e6 * (1 if buy else -1))
            x.has += -move if buy else move
            x.usd -= price * move / 1e6 * (1 if buy else -1)
            out.append({**t, "ts": now, "side": "SELL" if buy else "BUY", "size_u": round(move * 1e6), "price_u": price, "fee": "0", "source": "void",
                        "trade_id": f"{t['trade_id'].rsplit('-', 1)[0]}-{last}", "order_id": f"{t['order_id']}-void"})
        usd[bot] += x.usd
        done[bot] += [t["order_id"] for t in x.trades]
    for bot, ids in done.items():
        ids = list(dict.fromkeys(ids))
        out.append({"type": "correction", "mode": "paper-live", "ts": now, "bot_id": bot, "usd": round(usd[bot], 4) + 0.0,
                    "why": f"{len(ids)} trade{'s' * (len(ids) > 1)} taken back: {why}", "undoes": ids})
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="take back paper trades that could not have happened")
    ap.add_argument("telemetry", type=Path)
    ap.add_argument("frm", type=int, metavar="FROM_MS")
    ap.add_argument("to", type=int, metavar="TO_MS")
    ap.add_argument("why", help='the end of "3 trades taken back: ..."')
    ap.add_argument("--write", action="store_true", help="add the rows; only while the service is stopped")
    args = ap.parse_args(argv)
    new = undo(rows(args.telemetry.parent), args.frm, args.to, args.why, int(time.time() * 1000))
    for r in new:
        if r["type"] == "fill":
            print(f"{r['bot_id']:5} {'gives back' if r['side'] == 'SELL' else 'gets back'} {r['size_u'] / 1e6:g} shares at {r['price_u'] / 1e6:.4f} ({r.get('slug') or r['asset'][:12]})")
        else:
            print(f"{r['bot_id']:5} {r['usd']:+.2f}  {r['why']}")
    if args.write and new:
        with open(args.telemetry, "rb+") as fh:
            fh.seek(0, os.SEEK_END)
            if fh.tell():
                fh.seek(-1, os.SEEK_END)
                whole = fh.read(1) == b"\n"  # no: the last row was cut off when the process died
                fh.write(b"" if whole else b"\n")
            fh.write("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in new).encode())
    print(f"{args.telemetry}: {len(new)} rows {'added' if args.write else 'would be added (--write)'}")


if __name__ == "__main__":
    main()

"""What a fill was worth a few seconds later.

How a window ends is mostly luck: whether Bitcoin went up. The middle of the book a few seconds after a fill is not. A
bot that keeps paying more than that has no edge, however its day went. One ``mark`` row per fill (``Marks``).

    python -m polysim.marks data/paper --since 20261217-161250

adds the same up for the runs that ended before these rows existed, from the once-a-second books in their telemetry, and
leaves the totals for the dashboard in ``marks-before.json``."""

from __future__ import annotations

import argparse
import bisect
import heapq
import itertools
import json
import re
from collections import defaultdict
from pathlib import Path

from .fastjson import loads
from .windows import slug_window

AFTER_S = (1, 5, 15, 30)
WIDE_U = 50_000  # the middle of a book wider than 5 cents says nothing
KEEP = ("bot_id", "asset", "trade_id", "ts", "side", "liquidity", "price_u", "size_u", "fee")
NEVER = 1 << 62
BEFORE = "marks-before.json"


def worth(bid: int | None, ask: int | None) -> float | None:
    """A share's price now: the middle of its book, or the side that is left once one is gone (near the end nobody bids
    for the loser and nobody offers the winner)."""
    if bid is None or ask is None:
        side = bid if ask is None else ask
        return None if side is None else side / 1e6
    return round((bid + ask) / 2e6, 4) if ask - bid <= WIDE_U else None


def gained(fill: dict, worths: list[float | None]) -> list[tuple[int, float, float] | None]:
    """For each moment: one fill, its shares, and the dollars its shares were worth above what they cost (fee included)."""
    sign, shares, price = (1 if fill["side"] == "BUY" else -1), fill["size_u"] / 1e6, fill["price_u"] / 1e6
    return [None if x is None else (1, shares, sign * shares * (x - price) - float(fill.get("fee") or 0)) for x in worths]


def add(total: list[list[float]], more) -> None:
    for acc, x in zip(total, more):
        if x is not None:
            for i, v in enumerate(x):
                acc[i] += v


def nothing() -> list[list[float]]:
    return [[0, 0.0, 0.0] for _ in AFTER_S]


class Marks:
    """Follows every fill of the exchange ``ex`` for half a minute. ``books``: token -> the book as the bots see it."""

    def __init__(self, ex, books: dict, slug_of: dict[str, str]) -> None:
        self.ex, self.books, self.slug_of = ex, books, slug_of
        self.next = NEVER  # exchange time of the next look
        self._due: list[tuple[int, int, dict]] = []
        self._n = itertools.count()
        ex.listen(self._fill)

    def _fill(self, r: dict) -> None:
        if r["type"] == "fill":
            self._push({k: r.get(k) for k in KEEP} | {"worth": []})

    def _push(self, row: dict) -> None:
        heapq.heappush(self._due, (row["ts"] + 1000 * AFTER_S[len(row["worth"])], next(self._n), row))
        self.next = self._due[0][0]

    def look(self, now: int) -> None:
        """Note the prices that are due at the exchange time ``now``."""
        while self._due and self._due[0][0] <= now:
            at, _, row = heapq.heappop(self._due)
            w = slug_window(self.slug_of.get(row["asset"], ""))
            book = None if w is not None and at >= 1000 * (w[0] + w[1]) else self.books.get(row["asset"])  # over: the result counts
            row["worth"].append(worth(book.best_bid, book.best_ask) if book else None)
            if len(row["worth"]) < len(AFTER_S):
                self._push(row)
            else:
                self.ex._emit("mark", **row)
        self.next = self._due[0][0] if self._due else NEVER


def of_run(path: Path, totals: dict[str, list[list[float]]]) -> bool:
    """Add up a finished run's fills. False: it wrote ``mark`` rows itself."""
    books: dict[str, list[tuple]] = defaultdict(list)  # window -> (ts, bid and ask of Up, bid and ask of Down)
    side: dict[str, tuple[str, str]] = {}  # token -> window, outcome
    fills, seen = [], set()
    with open(path, "rb") as fh:
        for line in fh:
            head = line[:40]
            if b"features" in head:
                key = _KEY.search(line)
                if key is None or key.groups() in seen:  # every bot writes the same books
                    continue
                seen.add(key.groups())
                try:
                    r = loads(line)
                except ValueError:
                    continue
                books[r["window"]].append((r["ts"], *(round(1e6 * r[s][0][0]) if r.get(s) else None
                                                      for s in ("up_bids", "up_asks", "down_bids", "down_asks"))))
            elif b"order_link" in head:
                r = loads(line)
                if r.get("token"):
                    side[r["token"]] = (r["window"], r["outcome"])
            elif b'"fill"' in head:
                fills.append(loads(line))
            elif b'"mark"' in head:
                return False
    for r in fills:
        window, outcome = side.get(r["asset"], ("", ""))
        w, rows = slug_window(window), books.get(window, [])
        if w is None:
            continue
        found = []
        for after in AFTER_S:
            at = r["ts"] + 1000 * after
            i = bisect.bisect_left(rows, (at,))
            ok = i < len(rows) and rows[i][0] - at <= 1500 and at < 1000 * (w[0] + w[1])
            found.append(worth(*(rows[i][1:3] if outcome == "Up" else rows[i][3:5])) if ok else None)
        add(totals[r["bot_id"]], gained(r, found))
    return True


_KEY = re.compile(rb'"window": ?"([^"]+)".*?"ts": ?(\d{10})|"ts": ?(\d{10}).*?"window": ?"([^"]+)"')


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="What the fills of runs without mark rows were worth a few seconds later")
    ap.add_argument("paper_dir", type=Path)
    ap.add_argument("--since", default="")
    args = ap.parse_args(argv)
    totals: dict[str, list[list[float]]] = defaultdict(nothing)
    runs = sorted(p for p in args.paper_dir.iterdir() if p.name >= args.since and (p / "telemetry.jsonl").exists())
    for run in runs[:-1]:  # the newest is still running
        print(run.name, "added" if of_run(run / "telemetry.jsonl", totals) else "has its own rows", flush=True)
    tmp = args.paper_dir / (BEFORE + ".tmp")
    tmp.write_text(json.dumps({bot: [[n, round(shares, 2), round(usd, 4)] for n, shares, usd in x] for bot, x in totals.items()}))
    tmp.replace(args.paper_dir / BEFORE)


__all__ = ["AFTER_S", "BEFORE", "Marks", "add", "gained", "nothing", "worth"]

if __name__ == "__main__":
    main()

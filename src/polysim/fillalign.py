"""Line up another wallet's BTC Up/Down fills with our recorded books.

    polysim-fillalign --activity analysis/wallets/f1f2/activity-fresh.csv.gz \\
        data/raw/market-20261216-1*.pack.zst --out fills-f1f2.csv.gz

For every TRADE row of the wallet (activity CSV from polysim-wallets: one row
per fill, timestamp in whole seconds) whose token we recorded, it writes our
top of book for that token at the end of the second before the fill
(``bid``, ``ask``, ``mid``), the fill price against them, and the token's mid
1, 5, 30 and 60 s after the fill's second plus the window's result
(1 = the token won). For a buy, ``mid_after - price`` is what the fill was
worth that much later (negative = picked off); ``payout - price`` the final
result per share.

The summary (stdout, JSON) groups fills by series and by where they sat:
below the bid, at the bid, inside the spread, at or above the ask.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

from .events import ASK, BID, BookSnapshot, LevelUpdate, MarketResolved
from .feed import frame_data, is_frame, parse_data, read_records

BTC_RE = re.compile(r"^btc-updown-(5m|15m)-(\d+)$")
U = 1_000_000
AFTER = (1, 5, 30, 60)


def load_fills(path: Path) -> list[dict]:
    out = []
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        for r in csv.DictReader(fh):
            m = BTC_RE.match(r.get("slug") or "")
            if not m or r.get("type") != "TRADE" or not r.get("token_id"):
                continue
            start = int(m[2])
            out.append({"ts": int(r["timestamp"]), "slug": r["slug"], "series": m[1], "start": start,
                        "end": start + (300 if m[1] == "5m" else 900), "token": r["token_id"],
                        "outcome": r.get("outcome"), "side": r.get("side"), "price": float(r["price"]),
                        "size": float(r.get("size") or 0), "usdc": float(r.get("usdc_size") or 0)})
    return out


class Tops:
    """Per token: (second, bid, ask) at the end of every second with a change."""

    def __init__(self, tokens: set[str]) -> None:
        self.tokens = tokens
        self.books: dict[str, tuple[dict, dict]] = {}
        self.secs: dict[str, list[int]] = defaultdict(list)
        self.vals: dict[str, list[tuple[float | None, float | None]]] = defaultdict(list)
        self.dirty: set[str] = set()
        self.sec = None
        self.winner: dict[str, bool] = {}

    def _flush(self) -> None:
        for a in self.dirty:
            bids, asks = self.books[a]
            b = max(bids) / U if bids else None
            k = min(asks) / U if asks else None
            s = self.secs[a]
            if s and s[-1] == self.sec:
                self.vals[a][-1] = (b, k)
            else:
                s.append(self.sec)
                self.vals[a].append((b, k))
        self.dirty.clear()

    def on(self, ev) -> None:
        sec = ev.ts // 1000
        if self.sec is not None and sec > self.sec:
            self._flush()
        if self.sec is None or sec > self.sec:
            self.sec = sec
        if isinstance(ev, MarketResolved):
            self.winner[ev.winning_asset] = True
            return
        a = ev.asset
        if a not in self.tokens:
            return
        if isinstance(ev, BookSnapshot):
            self.books[a] = ({p: s for p, s in ev.bids if s > 0}, {p: s for p, s in ev.asks if s > 0})
        elif isinstance(ev, LevelUpdate):
            book = self.books.get(a)
            if book is None:
                return
            side = book[0] if ev.side == BID else book[1] if ev.side == ASK else None
            if side is None:
                return
            if ev.size_u > 0:
                side[ev.price_u] = ev.size_u
            else:
                side.pop(ev.price_u, None)
        else:
            return
        self.dirty.add(a)

    def finish(self) -> None:
        self._flush()

    def at(self, a: str, sec: int):
        """Top of book at the end of ``sec`` (the last change at or before it)."""
        s = self.secs.get(a)
        if not s:
            return None, None
        i = bisect.bisect_right(s, sec) - 1
        return self.vals[a][i] if i >= 0 else (None, None)


def _mid(bk):
    b, k = bk
    return (b + k) / 2 if b is not None and k is not None else None


def align(fills: list[dict], paths: list[Path]) -> tuple[list[dict], dict]:
    tops = Tops({f["token"] for f in fills})
    first = last = None
    for rec in read_records(paths):
        if not is_frame(rec):
            continue
        data = frame_data(rec)
        if data is None:
            continue
        for ev in parse_data(data):
            tops.on(ev)
            first = ev.ts if first is None else first
            last = ev.ts
    tops.finish()
    if first is None:
        return [], {}
    lo, hi = first // 1000 + 5, last // 1000 - 60
    tokens_of: dict[str, set[str]] = defaultdict(set)
    for f in fills:
        tokens_of[f["slug"]].add(f["token"])
    rows = []
    for f in fills:
        if not lo <= f["ts"] <= hi or f["token"] not in tops.secs:
            continue
        b, k = tops.at(f["token"], f["ts"] - 1)
        r = dict(f, bid=b, ask=k, mid=_mid((b, k)))
        for d in AFTER:
            r[f"mid_{d}s"] = _mid(tops.at(f["token"], f["ts"] + d))
        if f["token"] in tops.winner:
            r["payout"] = 1.0
        elif any(t in tops.winner for t in tokens_of[f["slug"]]):
            r["payout"] = 0.0  # the other outcome won
        else:  # no resolution seen: the mid shortly before the close (a loser's book empties after it)
            last_mid = _mid(tops.at(f["token"], f["end"] - 3))
            r["payout"] = None if last_mid is None or 0.1 < last_mid < 0.9 else (1.0 if last_mid > 0.5 else 0.0)
        p = f["price"]
        if b is None or k is None:
            r["where"] = "one-sided"
        elif p < b - 1e-9:
            r["where"] = "below bid"
        elif p <= b + 1e-9:
            r["where"] = "at bid"
        elif p < k - 1e-9:
            r["where"] = "inside"
        else:
            r["where"] = "at/above ask"
        rows.append(r)
    return rows, summary(rows)


def summary(rows: list[dict]) -> dict:
    out: dict = {"fills": len(rows)}
    groups = defaultdict(list)
    for r in rows:
        if r["side"] != "BUY":
            continue
        groups[(r["series"], "all")].append(r)
        groups[(r["series"], r["where"])].append(r)
    for (series, where), rs in sorted(groups.items()):
        g = {"n": len(rs), "usdc": round(sum(r["usdc"] for r in rs))}
        g["price_minus_mid_c"] = _avg([100 * (r["price"] - r["mid"]) for r in rs if r["mid"] is not None])
        for d in AFTER:
            g[f"markout_{d}s_c"] = _avg([100 * (r[f"mid_{d}s"] - r["price"]) for r in rs if r[f"mid_{d}s"] is not None],
                                        [r["size"] for r in rs if r[f"mid_{d}s"] is not None])
        g["payout_c"] = _avg([100 * (r["payout"] - r["price"]) for r in rs if r["payout"] is not None],
                             [r["size"] for r in rs if r["payout"] is not None])
        out[f"{series} {where}"] = g
    return out


def _avg(xs: list[float], ws: list[float] | None = None):
    if not xs:
        return None
    if ws is None or not sum(ws):
        return round(sum(xs) / len(xs), 2)
    return round(sum(x * w for x, w in zip(xs, ws)) / sum(ws), 2)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("market", nargs="+", type=Path, help="market recordings (.pack.zst or .jsonl.gz)")
    ap.add_argument("--activity", type=Path, required=True, help="the wallet's activity CSV (polysim-wallets)")
    ap.add_argument("--out", type=Path, default=None, help="per-fill rows (.csv.gz)")
    args = ap.parse_args(argv)
    fills = load_fills(args.activity)
    rows, summ = align(fills, args.market)
    if args.out and rows:
        with gzip.open(args.out, "wt", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()

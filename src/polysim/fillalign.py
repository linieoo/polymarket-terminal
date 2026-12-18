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

With ``--prices`` (price recordings: Binance, Chainlink via Gravia, Gamma
window numbers) every fill also gets the window's official result (Gamma
priceToBeat / finalPrice), Chainlink's distance from the strike at the fill
(bp), and Binance's move over the 10/30/60/300 s before it; the summary then
says whether the wallet buys with or against the recent move and how each
kind did. Market recordings are optional then (``--prices`` alone is cheap).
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


def _activity_rows(path: Path):
    """Rows of an activity CSV, or the ``activity`` rows of a polysim-wallets
    history file (``<wallet>.jsonl.gz``), deduplicated."""
    if path.name.endswith(".jsonl.gz"):
        from .wallets import read_lines

        seen = set()
        for x in read_lines(path):
            if x.get("src") != "activity":
                continue
            for r in x.get("data") or []:
                key = (r.get("transaction_hash"), r.get("type"), r.get("token_id"), r.get("side"), r.get("size"),
                       r.get("price"), r.get("timestamp"))
                if key not in seen:
                    seen.add(key)
                    yield {k: ("" if v is None else str(v)) for k, v in r.items()}
        return
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        yield from csv.DictReader(fh)


def load_fills(path: Path) -> list[dict]:
    out = []
    for r in _activity_rows(path):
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


class Spots:
    """Per source: sorted (ts ms, price); Gamma's official numbers per slug."""

    def __init__(self) -> None:
        self.ts: dict[str, list[int]] = defaultdict(list)
        self.px: dict[str, list[float]] = defaultdict(list)
        self.k: dict[str, float] = {}
        self.final: dict[str, float] = {}

    def load(self, paths: list[Path], sources=("binance", "chainlink")) -> None:
        from .events import PriceTick, WindowInfo
        from .prices import parse_price

        for rec in read_records(paths):
            src, raw = rec.get("src"), rec.get("raw")
            if not src or raw is None or src not in ("binance", "gravia", "gamma"):
                continue
            for ev in parse_price(src, raw, rec.get("recv_ns", 0)):
                if isinstance(ev, WindowInfo):
                    if ev.price_to_beat:
                        self.k[ev.asset] = float(ev.price_to_beat)
                    if ev.final_price:
                        self.final[ev.asset] = float(ev.final_price)
                elif isinstance(ev, PriceTick) and ev.source in sources:
                    try:
                        px = float(ev.price)
                    except ValueError:
                        continue
                    ts, pxs = self.ts[ev.source], self.px[ev.source]
                    if ts and ts[-1] // 250 == ev.ts // 250:  # one price per 250 ms is plenty here
                        ts[-1], pxs[-1] = ev.ts, px
                    else:
                        ts.append(ev.ts)
                        pxs.append(px)
        for src in self.ts:  # files can overlap a little at hour edges
            pairs = sorted(zip(self.ts[src], self.px[src]))
            self.ts[src] = [a for a, _ in pairs]
            self.px[src] = [b for _, b in pairs]

    def at(self, src: str, t_ms: int, max_age_ms: int = 5000) -> float | None:
        ts = self.ts.get(src)
        if not ts:
            return None
        i = bisect.bisect_right(ts, t_ms) - 1
        return self.px[src][i] if i >= 0 and t_ms - ts[i] <= max_age_ms else None


def add_prices(rows: list[dict], spots: Spots) -> None:
    for r in rows:
        k, fin = spots.k.get(r["slug"]), spots.final.get(r["slug"])
        r["k"], r["final"] = k, fin
        r["winner"] = None if k is None or fin is None else ("Up" if fin >= k else "Down")
        if r["winner"] is not None and r.get("outcome") in ("Up", "Down"):
            r["payout"] = 1.0 if r["outcome"] == r["winner"] else 0.0
        t = r["ts"] * 1000 + 999  # the fill happened somewhere in that second
        c = spots.at("chainlink", t)
        r["s_left"] = r["end"] - r["ts"]
        r["ck_vs_k_bp"] = round((c - k) / k * 1e4, 2) if c and k and r["ts"] >= r["start"] else None
        b = spots.at("binance", t)
        for d in (10, 30, 60, 300):
            b0 = spots.at("binance", t - d * 1000)
            r[f"bn_mv{d}_bp"] = round((b - b0) / b0 * 1e4, 2) if b and b0 else None


def price_summary(rows: list[dict]) -> dict:
    """Buys by whether they follow the 60 s Binance move, and by the
    Chainlink distance from the strike at the fill (sign: towards the side
    bought)."""
    out: dict = {}
    buys = [r for r in rows if r["side"] == "BUY" and r.get("payout") is not None]
    sgn = lambda r: 1 if r["outcome"] == "Up" else -1  # noqa: E731

    def g(rs):
        if not rs:
            return {"n": 0}
        sz = sum(r["size"] for r in rs)
        return {"n": len(rs), "usdc": round(sum(r["usdc"] for r in rs)),
                "win": round(sum(r["payout"] for r in rs) / len(rs), 3),
                "avg_price": round(sum(r["price"] * r["size"] for r in rs) / sz, 3) if sz else None,
                "payout_c": round(100 * sum((r["payout"] - r["price"]) * r["size"] for r in rs) / sz, 2) if sz else None}

    for series in ("5m", "15m"):
        rs = [r for r in buys if r["series"] == series]
        if not rs:
            continue
        out[f"{series} all"] = g(rs)
        out[f"{series} pre-open"] = g([r for r in rs if r["ts"] < r["start"]])
        for d in (10, 60, 300):
            k = f"bn_mv{d}_bp"
            out[f"{series} with {d}s move"] = g([r for r in rs if r[k] is not None and r[k] * sgn(r) > 0])
            out[f"{series} against {d}s move"] = g([r for r in rs if r[k] is not None and r[k] * sgn(r) < 0])
        for lo, hi in ((-1e9, -5), (-5, 0), (0, 5), (5, 15), (15, 1e9)):
            out[f"{series} ck_vs_k toward side {lo}..{hi} bp"] = g(
                [r for r in rs if r["ck_vs_k_bp"] is not None and lo <= r["ck_vs_k_bp"] * sgn(r) < hi])
    return out


def _mid(bk):
    b, k = bk
    return (b + k) / 2 if b is not None and k is not None else None


def align(fills: list[dict], paths: list[Path]) -> tuple[list[dict], dict]:
    if not paths:  # prices only
        return [dict(f) for f in fills], {"fills": len(fills)}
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
    ap.add_argument("market", nargs="*", type=Path, help="market recordings (.pack.zst or .jsonl.gz)")
    ap.add_argument("--prices", nargs="*", type=Path, default=[], help="price recordings (prices-*.jsonl.gz)")
    ap.add_argument("--since", default=None, help="only fills at or after (YYYY-MM-DDTHH:MM, UTC)")
    ap.add_argument("--until", default=None)
    ap.add_argument("--activity", type=Path, required=True, help="the wallet's activity CSV (polysim-wallets)")
    ap.add_argument("--out", type=Path, default=None, help="per-fill rows (.csv.gz)")
    args = ap.parse_args(argv)
    fills = load_fills(args.activity)
    from datetime import datetime, timezone

    def _s(x):
        return int(datetime.fromisoformat(x).replace(tzinfo=timezone.utc).timestamp()) if x else None
    lo, hi = _s(args.since), _s(args.until)
    fills = [f for f in fills if (lo is None or f["ts"] >= lo) and (hi is None or f["ts"] < hi)]
    rows, summ = align(fills, args.market)
    if args.prices:
        spots = Spots()
        spots.load(args.prices)
        add_prices(rows, spots)
        summ["prices"] = price_summary(rows)
    if args.out and rows:
        with gzip.open(args.out, "wt", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()

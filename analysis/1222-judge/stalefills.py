"""How old was a bot's picture of the market when it sent each order, and what became of the fill? Read-only.

    nice -n 19 ~/polysim-venv/bin/python stalefills.py ~/polymarket-terminal/data/paper --since 20261217-161250 --out stalefills.csv.gz

One line a fill: run, bot, window, bought?, maker?, exchange ms, price, shares, fee, limit, stale (ms between the newest market message the bot had seen and its order), delay (how late that message had come), worth 5 s and 30 s later,
won (1/0, empty: not settled in its run)."""
import argparse
import bisect
import csv
import gzip
import time
from collections import defaultdict
from pathlib import Path

from polysim.fastjson import loads
from polysim.marks import _KEY, worth

ap = argparse.ArgumentParser()
ap.add_argument("paper", type=Path)
ap.add_argument("--since", default="20261217-161250")
ap.add_argument("--out", type=Path, default=Path("stalefills.csv.gz"))
a = ap.parse_args()
total = 0
with gzip.open(a.out, "wt", newline="") as fh:
    w = csv.writer(fh)
    w.writerow("run bot window outcome buy maker ts price shares fee limit stale delay w5 w30 won".split())
    for path in sorted(a.paper.glob("*/telemetry.jsonl")):
        run = path.parent.name
        if run < a.since:
            continue
        t0, orders, fills, side, won, books, seen = time.time(), {}, [], {}, {}, defaultdict(list), set()
        with open(path, "rb") as f:
            for line in f:
                head = line[:60]
                try:
                    if b"features" in head:
                        key = _KEY.search(line)
                        if key is None or key.groups() in seen:  # every bot writes the same books
                            continue
                        seen.add(key.groups())
                        r = loads(line)
                        books[r["window"]].append((r["ts"], *(round(1e6 * r[s][0][0]) if r.get(s) else None for s in ("up_bids", "up_asks", "down_bids", "down_asks"))))
                    elif b"order_submitted" in head:
                        o = loads(line)["order"]
                        orders[o["order_id"]] = (o["send_ts"] - o["seen_ts"], o["seen_feed_delay_ms"], o["price_u"] / 1e6)
                    elif b"order_link" in head:
                        r = loads(line)
                        if r.get("token"):
                            side[r["token"]] = (r["window"], r["outcome"])
                    elif b'"fill"' in head:
                        r = loads(line)
                        fills.append((r["bot_id"], r["asset"], r["side"], r.get("liquidity"), r["ts"], r["price_u"] / 1e6, r["size_u"] / 1e6, float(r.get("fee") or 0), r["order_id"]))
                    elif b'"settlement"' in head:
                        r = loads(line)
                        won[r["bot_id"], r["asset"]] = int(bool(r["winner"]))
                except (ValueError, KeyError, TypeError, IndexError):
                    continue
        for bot, asset, s, liq, ts, price, n, fee, oid in fills:
            window, outcome = side.get(asset, ("", ""))
            rows, later = books.get(window, []), []
            for after in (5, 30):
                i = bisect.bisect_left(rows, (ts + 1000 * after,))
                later.append(worth(*(rows[i][1:3] if outcome == "Up" else rows[i][3:5])) if i < len(rows) and rows[i][0] - ts - 1000 * after <= 1500 else None)
            stale, delay, limit = orders.get(oid, (None, None, None))
            w.writerow([run, bot, window, outcome, int(s == "BUY"), int(liq == "maker"), ts, price, round(n, 2), round(fee, 5), limit, stale, delay, *later, won.get((bot, asset))])
        total += len(fills)
        print(time.strftime("%H:%M:%S", time.gmtime()), run, f"{path.stat().st_size / 1e6:.0f} MB,", len(orders), "orders,", len(fills), "fills,", f"{time.time() - t0:.0f} s", flush=True)
print("DONE", total, "fills")

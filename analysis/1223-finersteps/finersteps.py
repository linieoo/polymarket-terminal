"""Polymarket's finer price steps (Wed 23 Dec 2026, 9:00 AM New York = 14:00 UTC), before and after, from the paper bots' own records. Read-only.

    nice -n 19 ~/polysim-venv/bin/python finersteps.py ~/polymarket-terminal/data/paper --at 2026-12-23T14:00 --hours 1

1. books of the BTC 5m and 15m windows by price: how often the best offer lies between whole cents, the spread, what $20 costs above the middle
2. orders of every bot: how many between whole cents, what was refused and why
3. fills by bot family: price, fee, what a share was worth 5 s later
4. how late our process and the feed were, load, memory"""
import argparse
import collections
import json
import re
from datetime import datetime, timezone
from pathlib import Path

try:
    from polysim.fastjson import loads
except ImportError:
    from json import loads

ap = argparse.ArgumentParser()
ap.add_argument("paper", type=Path)
ap.add_argument("--at", default="2026-12-23T14:00")
ap.add_argument("--hours", type=float, default=1, help="how long before")
ap.add_argument("--until", default="")
a = ap.parse_args()
ms = lambda t: int(datetime.fromisoformat(t).replace(tzinfo=timezone.utc).timestamp() * 1000)
AT, END = ms(a.at), ms(a.until) if a.until else 1 << 62
START = AT - int(a.hours * 3_600_000)
TS, KEY = re.compile(rb'"ts": ?(\d{13})'), re.compile(rb'"window": ?"([^"]+)"')
BANDS = ("under 10c", "10 to 90c", "over 90c")
band = lambda p: BANDS[0] if p < 0.0995 else BANDS[2] if p > 0.9005 else BANDS[1]
fine = lambda p: round(p * 1000) % 10 != 0
when = lambda ts: "after" if ts >= AT else "before"


def seek(fh, size):
    """Go to about where the rows of START begin (rows are in order of time, more or less)."""
    lo, hi = 0, size
    while hi - lo > 1 << 21:
        mid = (lo + hi) // 2
        fh.seek(mid)
        fh.readline()
        ts = next((int(m[1]) for m in (TS.search(fh.readline()) for _ in range(40)) if m), None)
        if ts is None or ts >= START - 5000:
            hi = mid
        else:
            lo = mid
    fh.seek(lo)
    if lo:
        fh.readline()


books = collections.defaultdict(lambda: collections.defaultdict(list))
orders, refused = collections.Counter(), collections.Counter()
buys, marks = collections.defaultdict(list), collections.defaultdict(list)
a1fav, health, seen, first, last = collections.Counter(), collections.defaultdict(list), set(), None, None
fam = lambda b: re.match(r"[a-z]+", b)[0]
for run in sorted(p for p in a.paper.iterdir() if (p / "telemetry.jsonl").exists())[-6:]:
    f = run / "telemetry.jsonl"
    if f.stat().st_mtime * 1000 < START:
        continue
    with open(f, "rb") as fh:
        seek(fh, f.stat().st_size)
        for line in fh:
            head = line[:44]
            if b"features" in head:
                t, w = TS.search(line), KEY.search(line)
                if not t or not w or (k := (w[1], int(t[1]) // 1000)) in seen or not START <= int(t[1]) < END:
                    continue
                seen.add(k)
                try:
                    r = loads(line)
                except ValueError:
                    continue
                for bids, asks in ((r["up_bids"], r["up_asks"]), (r["down_bids"], r["down_asks"])):
                    if not bids or not asks:
                        continue
                    b0, a0, usd, n = float(bids[0][0]), float(asks[0][0]), 20.0, 0.0
                    for p, s in asks:
                        take = min(usd, float(p) * float(s))
                        usd, n = usd - take, n + take / float(p)
                    books[band(a0)][when(r["ts"])].append((fine(a0), 100 * (a0 - b0), 100 * (20 / n - (a0 + b0) / 2) if usd < 1e-6 else None, float(asks[0][1])))
                continue
            if not (b"order_" in head or b'"fill"' in head or b'"mark"' in head):
                continue
            try:
                r = loads(line)
            except ValueError:
                continue
            k = r["type"]
            ts = r.get("ts") or r.get("send_ts") or (r.get("order") or {}).get("send_ts") or 0
            if not START <= ts < END:
                continue
            first, last = min(first or ts, ts), max(last or ts, ts)
            if k == "order_submitted":
                o = r["order"]
                p = o["price_u"] / 1e6
                orders[when(ts), "between cents" if fine(p) else "whole cents"] += 1
                if o["bot_id"] == "a1fav":
                    a1fav[when(ts), "between cents" if fine(p) else "whole cents"] += 1
            elif k == "order_rejected" or (k == "order_link" and r.get("status") == "rejected"):
                why = re.sub(r"0x\w+|\d{6,}", "#", str(r.get("reason") or r.get("error") or ""))[:110]
                refused[when(ts), k, why] += 1
            elif k == "fill" and r["side"] == "BUY":
                buys[fam(r["bot_id"]), when(ts)].append((r["price_u"] / 1e6, r["size_u"] / 1e6, float(r.get("fee") or 0), fine(r["price_u"] / 1e6)))
            elif k == "mark" and r["side"] == "BUY" and r["worth"][1] is not None:
                p = r["price_u"] / 1e6
                marks[fam(r["bot_id"]), band(p), when(ts)].append(100 * (r["worth"][1] - p - float(r.get("fee") or 0) / (r["size_u"] / 1e6)))
    h = run / "health.jsonl"
    for line in open(h, "rb") if h.exists() else ():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if START <= r.get("ts", 0) < END and all(v is not None for k in ("own_ms", "feed_ms") for v in r.get(k) or [None]):  # a row without frames has neither
            health[when(r["ts"])].append(r)

mean = lambda x: sum(x) / len(x) if x else float("nan")
clock = lambda t: datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%d %b %H:%M:%S")
print(f"records from {clock(first)} to {clock(last)} UTC, the change at {clock(AT)}" if first else "no records in this span")
print("\n1. books (one look a second and window, both sides)\n   price        when      looks  best offer between cents  spread c  $20 cost above the middle c  shares at the best offer")
for b in BANDS:
    for w in ("before", "after"):
        x = books[b][w]
        if x:
            cost = [r[2] for r in x if r[2] is not None]
            print(f"   {b:12} {w:7} {len(x):7,} {100 * mean([r[0] for r in x]):22.0f} % {mean([r[1] for r in x]):9.2f} {mean(cost):20.2f} ({100 * len(cost) / len(x):.0f} %) {sorted(r[3] for r in x)[len(x) // 2]:18.0f}")
print("\n2. orders:", {f"{w} {k}": n for (w, k), n in sorted(orders.items(), reverse=True)}, "| a1fav:", {f"{w} {k}": n for (w, k), n in sorted(a1fav.items(), reverse=True)})
for (w, k, why), n in sorted(refused.items(), key=lambda x: (x[0][0], -x[1]))[:24]:
    print(f"   refused {w:6} {n:5}  {k:14} {why}")
print("\n3. buys by family: n, average price c, fee c a share, between cents, then worth 5 s later less price and fee, by price")
for f_ in sorted({k[0] for k in buys}):
    for w in ("before", "after"):
        x = buys.get((f_, w))
        if x:
            sh = sum(r[1] for r in x)
            m = "   ".join(f"{b} {mean(v):+.1f} (±{(sum((i - mean(v)) ** 2 for i in v) / len(v) / len(v)) ** .5:.1f}, {len(v)})" for b in BANDS if (v := marks.get((f_, b, w))))
            print(f"   {f_:3} {w:7} {len(x):5} {100 * sum(r[0] * r[1] for r in x) / sh:6.1f} {100 * sum(r[2] for r in x) / sh:5.2f} {100 * mean([r[3] for r in x]):4.0f} %   {m}")
print("\n4. server (one row per 10 s): median, 90 % and worst of our own delay in ms, of the feed's delay, load, free memory MB")
for w in ("before", "after"):
    h = health[w]
    if h:
        q = lambda k, i, f=0.5: sorted(r[k][i] for r in h)[min(len(h) - 1, int(f * len(h)))]
        print(f"   {w:7} own {q('own_ms', 0):.1f} / {q('own_ms', 1):.1f} / {max(r['own_ms'][2] for r in h):.0f}   feed {q('feed_ms', 0):.0f} / {q('feed_ms', 1):.0f} / {max(r['feed_ms'][2] for r in h):.0f}   "
              f"load {mean([r['load'] for r in h]):.1f}   free {mean([r['mem_free_mb'] for r in h]):.0f}   frames a second {mean([r['frames'] for r in h]) / 10:.0f}   worst freeze {max(r['stall_ms'] for r in h):.0f} ms")

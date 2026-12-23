"""What the reward bots' fills were worth later, by the middle of the book, next to what they were paid. From the service's own record.

    python rewardmids.py telemetry.jsonl[.gz] middles.jsonl[.gz] --since "2026-12-22 22:03"

A fill counts as a bet on Yes (bought Yes or sold No) or against it; its worth later is the middle of the book then less the price, cents a share. Fills of all bots in markets of one event count as one (errors in brackets: one standard error).
"What a market costs us a day" sets the loss against the time our orders stood there, by what the market promised at the time (`quoting` rows, one every ten minutes): where the loss is larger than the promise, the bots should stay out."""
import argparse
import bisect
import calendar
import collections
import gzip
import json
import time

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("telemetry")
ap.add_argument("middles")
ap.add_argument("--since", default="2026-12-22 22:03")
ap.add_argument("--worst", type=int, default=12)
a = ap.parse_args()
since = calendar.timegm(time.strptime(a.since, "%Y-%m-%d %H:%M"))
AFTER = (300, 1800, 3600, 7200)


def rows(path):
    with (gzip.open if path.endswith("gz") else open)(path, "rt") as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except ValueError:
                continue


mids = collections.defaultdict(lambda: ([], []))
end = 0
for r in rows(a.middles):
    end = r["ts"] / 1000
    for c, m in r["m"].items():
        mids[c][0].append(end)
        mids[c][1].append(m)
R = [r for r in rows(a.telemetry)]
F = []
for r in R:
    if r["type"] != "fill" or r["ts"] / 1000 < since:
        continue
    i, t, yes = r["market_info"], r["ts"] / 1000, r["asset"] == r["market_info"]["yes"]
    s, p, n = (1 if yes == (r["side"] == "BUY") else -1), r["price_u"] / 1e6 if yes else 1 - r["price_u"] / 1e6, r["size_u"] / 1e6
    ts, ms = mids[r["market"]]
    row = dict(bot=r["bot_id"], t=t, slug=r["slug"], event=i["event"], q=i["question"], v=i["v"], end=i["end"], created=i["created"], s=s, p=p, n=n, buy=r["side"] == "BUY", cause=r["source"], fee=float(r["fee"]))
    for h in (*AFTER, None):
        at = end if h is None else t + h
        j = bisect.bisect_right(ts, at) - 1
        row["last" if h is None else f"w{h}"] = 100 * (s * (ms[j] - p) - row["fee"] / n) if j >= 0 and at <= end else np.nan
    F.append(row)
F = pd.DataFrame(F)
print(f"{len(F)} fills in {F.event.nunique()} events, {F.n.sum():.0f} shares, from {time.strftime('%d %H:%M', time.gmtime(F.t.min()))} to {time.strftime('%d %H:%M', time.gmtime(end))} UTC")


def cell(g, c):
    g = g[g[c].notna()]
    if g.event.nunique() < 4:
        return f"{'-':>15s}"
    m = (g.n * g[c]).sum() / g.n.sum()
    e = (g.n * (g[c] - m)).groupby(g.event).sum()
    return f"{m:+6.2f} (±{np.sqrt((e**2).sum()) / g.n.sum():5.2f})"


def show(name, g):
    print(f"  {name:34s} {len(g):4d} fills {g.n.sum():7.0f} shares {g.event.nunique():3d} events | 5 min {cell(g, 'w300')} | 30 min {cell(g, 'w1800')} | 1 h {cell(g, 'w3600')} | 2 h {cell(g, 'w7200')} | now {cell(g, 'last')}")


show("all", F)
for name, key in (("why it was filled", "cause"), ("largest distance that counts", "v")):
    print(name)
    for k, g in F.groupby(key):
        show(str(k), g)
print("price of the dearer side")
top = np.maximum(F.p, 1 - F.p)
for lo, hi in ((0.5, 0.6), (0.6, 0.75), (0.75, 0.9), (0.9, 1.01)):
    show(f"{100 * lo:.0f} to {100 * hi:.0f}c", F[(top >= lo) & (top < hi)])
print("by bot, with its pay over the same hours")
hours = (end - since) / 3600
for b in sorted(F.bot.unique(), key=lambda b: int(b[1:])):
    v = [r for r in R if r.get("bot_id") == b and r["type"] == "open_value" and r["ts"] / 1000 >= since]
    paid = sum(r["usd"] for r in R if r["type"] == "reward" and r["bot_id"] == b and r["ts"] / 1000 >= since)
    g = F[F.bot == b]
    if v:
        first, last = v[0], v[-1]
        h = (last["ts"] - first["ts"]) / 3.6e6
        worth = (last["cash"] + last["value"] + last["not_booked"]) - (first["cash"] + first["value"] + first["not_booked"])
        got = sum(r["usd"] for r in R if r["type"] == "reward" and r["bot_id"] == b and first["ts"] < r["ts"] <= last["ts"]) + last["not_booked"] - first["not_booked"]
        print(f"  {b:4s} {h:5.2f} h | paid {24 * got / h:6.0f} a day | trading {24 * (worth - got) / h:7.0f} a day | net {24 * worth / h:7.0f} a day | {len(g):4d} fills {g.n.sum():7.0f} shares | pay a share {100 * got / g.n.sum():6.2f}c | 30 min later {cell(g, 'w1800')} | now {cell(g, 'last')}")
print("what a market costs us a day (loss by the middle now; time our orders stood there), all bots")
stood = []  # every ten minutes: bot, market, its age and what it promised
for r in R:
    if r["type"] == "quoting" and r["ts"] / 1000 >= since:
        stood += [(r["bot_id"], slug, r["ts"] / 1000, x[2]) for slug, x in r["markets"].items() if x[0] or x[1]]
S = pd.DataFrame(stood, columns="bot slug t usd".split()).sort_values("t")
F = pd.merge_asof(F.sort_values("t"), S.rename(columns={"t": "seen", "usd": "promise"}).sort_values("seen"), left_on="t", right_on="seen", by=["bot", "slug"], direction="nearest", tolerance=1200)
for lo, hi in zip(E := (0, 1, 2, 3, 5, 8, 15, 1e9), E[1:]):
    x, y = F[(F.promise >= lo) & (F.promise < hi)], S[(S.usd >= lo) & (S.usd < hi)]
    if len(x):
        days, usd = len(y) / 144, (x.n * x["last"] / 100).groupby(x.event).sum()
        print(f"  promised {lo:2.0f} to {hi if hi < 1e9 else np.inf:3.0f} dollars | {days:6.1f} market-days, promised {y.usd.mean():6.2f} a day | cost {-usd.sum() / days:6.2f} a day (±{np.sqrt((usd**2).sum()) / days:5.2f}) | {len(x):4d} fills {x.n.sum():6.0f} shares {x.event.nunique():3d} events, now {cell(x, 'last')}")
print("age of the market at the fill, days")
F["age"] = ((F.t - F.created) / 86400).where(F.created > 0, 1e4)  # unknown: an old one
for lo, hi in zip(E := (0, 0.25, 1, 2, 4, 8, 30, 1e9), E[1:]):
    show(f"{lo:g} to {hi:g}" if hi < 1e9 else f"over {lo:g}", F[(F.age >= lo) & (F.age < hi)])
print("the largest losses by event (all bots, by the middle now)")
E = F.assign(usd=F.n * F["last"] / 100).groupby(["event", "q"]).agg(usd=("usd", "sum"), fills=("n", "size"), shares=("n", "sum"), bots=("bot", "nunique"), first=("p", "first")).sort_values("usd")
for (e, q), r in pd.concat([E.head(a.worst), E.tail(4)]).iterrows():
    print(f"  {r.usd:+7.1f} {r.fills:3.0f} fills {r.shares:6.0f} shares {r.bots:2.0f} bots | {r['first']:.2f} | {q[:110]}")

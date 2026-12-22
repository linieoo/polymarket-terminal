"""Where do the reward bots earn and lose?  rewardwhere.py telemetry.jsonl [--since "2026-12-22 19:15"] [--bots r1,r10]

Pay (booked rows, by market) against what the fills of that market are worth now (last known middle, from the bots' own holdings and later fills), by age of the market, distance `v`, volume, kind and cause of the fill.
All bots together count every market several times: the table says where, not how much."""
import argparse
import calendar
import collections
import json
import re
import time

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("file")
ap.add_argument("--since", default="2026-12-22 19:15")
ap.add_argument("--bots", default="")
a = ap.parse_args()
since = calendar.timegm(time.strptime(a.since, "%Y-%m-%d %H:%M"))
src = open(__file__.replace("rewardwhere", "farmersjudge")).read()
exec(src[src.index("KIND = ["):src.index("wallets = list")])
R = [json.loads(x) for x in open(a.file)]
pick = set(a.bots.split(",")) if a.bots else None
R = [r for r in R if r["ts"] / 1000 >= since and (pick is None or r.get("bot_id") in pick)]
last = {}  # the newest middle of each market we know of: between our own orders
for r in R:
    if r["type"] == "quoting":
        for slug, x in r["markets"].items():
            if x[0] and x[1]:
                last[slug] = (x[0][0] + x[1][0]) / 2
rows, info = [], {}
for r in R:
    if r["type"] != "fill":
        continue
    m, yes, buy = r["market_info"], r["asset"] == r["market_info"]["yes"], r["side"] == "BUY"
    info[m["slug"]] = m
    p, n = r["price_u"] / 1e6, r["size_u"] / 1e6
    worth = last.get(m["slug"])
    gain = np.nan if worth is None else ((worth if yes else 1 - worth) - p) * n * (1 if buy else -1) - float(r["fee"])
    rows.append(dict(bot=r["bot_id"], slug=m["slug"], cause=r["source"], buy=buy, n=n, p=p, gain=gain, age=(r["ts"] / 1000 - m["created"]) / 3600, v=100 * m["v"], vol=m["volume"], kind=kind(m["question"]), rate=m["rate"], hour=time.strftime("%H", time.gmtime(r["ts"] / 1000))))
F = pd.DataFrame(rows)
paid = collections.Counter()
for r in R:
    if r["type"] == "reward":
        for slug, usd in r.get("markets", {}).items():
            paid[slug] += usd
print(f"{len(F)} fills in {F.slug.nunique()} markets, worth unknown for {F.gain.isna().sum()}; paid ${sum(paid.values()):.2f} in {len(paid)} markets")
F["paid"] = 0.0
pd.set_option("display.width", 200)


def tab(by, name):
    g = F[F.gain.notna()].groupby(by, observed=True)
    print("\n" + name)
    print(pd.DataFrame(dict(fills=g.size(), markets=g.slug.nunique(), shares=g.n.sum(), gain=g.gain.sum(), cents=100 * g.gain.sum() / g.n.sum())).round(2).to_string())


tab("cause", "cause (sold: our own sales to the best bids, with fee)")
tab(pd.cut(F.age, [-1, 1, 3, 6, 24, 72, 168, 720, 1e6]), "age of the market, hours")
tab("v", "v, cents")
tab(pd.cut(F.vol, [-1, 0, 100, 500, 2000, 1e4, 1e6]), "dollars traded in the last 24 hours")
tab("kind", "kind")
tab(pd.cut(F.n, [0, 10, 25, 50, 100, 1000]), "shares of the fill")
tab("bot", "bot")
x = F[F.gain.notna()].groupby("slug").agg(fills=("n", "size"), shares=("n", "sum"), gain=("gain", "sum"), age=("age", "min"))
x["paid"] = pd.Series(paid)
print("\nworst and best markets"); print(pd.concat([x.sort_values("gain").head(8), x.sort_values("gain").tail(4)]).round(2).to_string())

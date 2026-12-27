"""Do winners of the first half keep winning in the second? By sport, measure, size of the game, hours before the start.   sport2.py DIR"""
import sys
from sportstudy import *
import numpy as np, pandas as pd
T, G, M = load(); T = T[(T.game == 1) & T.won.notna() & T.c.between(.03, .95)]; F = T.drop_duplicates(["tok", "w"]).copy(); F["usd1"] = F.c * F.sh; F["pn"] = shares(F.c) * gain(F.c, F.won, F.rate); F["cost"] = shares(F.c) * F.c; F["raw"] = shares(F.c) * (F.won - F.c); F["left"] = (F.start - F.ts) / 3600; F["v"] = F.ev.map(G.v); tags = G.tags
def sport(t):
    t = set(t.split())
    for k in ("esports", "soccer", "basketball", "tennis", "hockey", "nfl", "cfb", "cricket", "ufc", "mma", "baseball", "darts", "table-tennis", "rugby", "golf"):
        if k in t: return "football US" if k in ("nfl", "cfb") else k
    return "other"
G["sport"] = G.tags.map(sport); F["sport"] = F.ev.map(G.sport); mid = F.ts.quantile(.5); print("middle", pd.to_datetime(mid, unit="s"), "| fee rates", F.groupby("sport").rate.mean().round(3).to_dict())
def res(name, g):
    q = g.groupby("ev")[["pn", "raw"]].sum(); n = len(g)
    if n < 30: return f"{name} {n} bets"
    return f"{name:26s} {n:6d} bets {g.w.nunique():5d} wallets {len(q):5d} games: {100 * g.pn.sum() / g.cost.sum():+6.2f}% (before fees {100 * g.raw.sum() / g.cost.sum():+6.2f}%, t {q.raw.mean() / q.raw.std() * len(q) ** .5:+.1f})"
print("everybody by sport:"); [print("  ", res(k, g)) for k, g in F.groupby("sport")]
def halves(F, label, least, cut):
    a, b = F[F.done < mid], F[F.ts >= mid]; e = a.groupby(["w", "ev"])[["raw", "cost"]].sum(); s = e.groupby("w").raw.agg(["mean", "std", "size"]); t = s["mean"] / s["std"].clip(lower=1) * s["size"] ** .5; good = t[(s["size"] >= least) & (t >= cut)].index; bad = t[(s["size"] >= least) & (t <= -cut)].index
    print(f"  {label:22s} {least}+ games, t over {cut}: " + res("winners", b[b.w.isin(good)]) + " | " + res("losers", b[b.w.isin(bad)]))
print("wallets by their first half, bets of the second half:")
for least, cut in ((10, 1.5), (10, 2.5), (30, 1.5), (30, 2.5), (100, 1.5), (100, 2.5)): halves(F, "all sports", least, cut)
for k, g in F.groupby("sport"):
    if len(g) > 20000: halves(g, k, 15, 1.5)
halves(F[F.v < 50000], "games under $50,000", 15, 1.5); halves(F[F.v > 1e6], "games over $1 million", 15, 1.5); halves(F[F.left > 12], "over 12 h before", 15, 1.5); halves(F[F.left < 1], "last hour", 15, 1.5); halves(F[F.usd1 >= 500], "bets of $500+", 15, 1.5); halves(F[F.usd1 < 100], "bets under $100", 15, 1.5)

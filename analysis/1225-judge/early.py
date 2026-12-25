"""What early sales cost: every sale of the slow bots against what the share paid at the end, first 53 hours and since."""
import json, numpy as np, pandas as pd
def load(pkl, res, ms):
    return pd.read_pickle(pkl), json.load(open(res))
F = pd.read_pickle("fills.pkl"); W = {**json.load(open("/home/user/slowcheck/results.json")), **json.load(open("results.json"))}
S = F[(F.act == "SELL") & (F.ts >= 1798103580000)].copy(); S["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(S.slug, S.yes)]; S = S[S.won.notna()]; S["c"] = 100 * (S.p - S.fee / S.n - S.won); print(len(S), "sales since Thursday")
def j(g):
    m = np.average(g.c, weights=g.n); e = ((g.c - m) * g.n).groupby(g["T"]).sum(); return f"{len(g):5d} sales, {g.n.sum():7.0f} shares, {g['T'].nunique():3d} ends: {m:+5.1f}c a share (+-{np.sqrt((e**2).sum())/g.n.sum():.1f}) against holding"
print("all", j(S))
for k, g in S.groupby("kind"): print(f"  {k:8s}", j(g))
for b, g in S.groupby("bot"): print(f"  {b:6s}", j(g), f"= ${(g.c*g.n).sum()/100:+.0f}")

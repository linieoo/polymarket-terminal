"""Pairs of bots by market end: do they win at different times?  python hedge.py OUTDIR... BOT,BOT,..."""
import sys, re, numpy as np, pandas as pd
bots = sys.argv[-1].split(","); P = pd.concat([pd.read_pickle(o + "/pos.pkl") for o in sys.argv[1:-1]]).drop_duplicates(["svc", "bot", "asset", "run"] if len(sys.argv) > 2 else None)
def endof(p):
    if p.end == p.end and p.end: return int(p.end)
    m = re.search(r"-(\d+)([mh])-(\d{10})$", p.slug if isinstance(p.slug, str) else "")
    if m: return int(m[3]) + int(m[1]) * (60 if m[2] == "m" else 3600)
    return int((p.tend if p.tend == p.tend and p.tend else p.t0) // 1000 // 300 * 300)
P = P[P.bot.isin(bots) & ~P.open].copy(); P["e"] = [endof(p) for p in P.itertuples()]; P["h"] = (P.e + 1799) // 3600 * 3600
E = P.pivot_table(index="h", columns="bot", values="pnl", aggfunc="sum").reindex(columns=bots); print(E.count().to_dict())
Z = E.fillna(0); print("correlation by hour (hours without a bet count as 0)"); print(Z.corr().round(2).to_string())
for b in bots[1:]:
    a = bots[0]; x = Z[a]; y = Z[b]; w = y.std() and x.std() / y.std(); s = lambda v: v.mean() / v.std() * len(v) ** .5
    print(f"{a} {x.sum():+.0f} (t {s(x):+.1f}), {b} {y.sum():+.0f} (t {s(y):+.1f}), together at equal swings t {s(x + w * y):+.1f}; in the 15 worst hours of {a} ({x.sort_values()[:15].sum():+.0f}) {b} made {y[x.sort_values().index[:15]].sum():+.0f}; in the 15 worst of {b} ({y.sort_values()[:15].sum():+.0f}) {a} made {x[y.sort_values().index[:15]].sum():+.0f}")

"""Limit orders of the slow bots on 22 Dec: what each kind of fill was worth later and where our order lay in the real book.
kind of fill: through / queue = a real trade came; crossed = a real offer came to our price; late = "somebody faster took it" (assumed)."""
import sys, gzip, json, collections, numpy as np, pandas as pd
import tape; from tape import kind, deltas
D = "/home/user/audit/d/live/"; T0 = pd.Timestamp("2026-12-22 04:33", tz="UTC").timestamp()
tape.vols(); M = tape.load(); R = []; HD = {}
rows = [json.loads(l) for l in gzip.open(D + "live-slow.jsonl.gz", "rt") if '"fill"' in l[:80] and '"maker"' in l]
for r in rows:
    if r["type"] != "fill" or r["liquidity"] != "maker" or r["ts"] / 1000 < T0 or r["slug"] not in M: continue
    k = r["slug"]; A = M[k]; t, S, f, b, bs, a, as_ = A.T
    if k not in HD: d = deltas(t, S, f, k); HD[k] = np.r_[0, np.cumsum(d[:-1] * np.diff(np.log(S)))]
    hd = HD[k]; i = r["market_info"]; ts = r["ts"] / 1000; yes = r["asset"] == i["yes"]; s = 1 if r["side"] == "BUY" else -1; p, n = r["price_u"] / 1e6, r["size_u"] / 1e6
    j = min(np.searchsorted(t, ts), len(t) - 1)
    if abs(t[j] - ts) > 60: continue
    B, Q = (b[j], a[j]) if yes else (1 - a[j], 1 - b[j]); mine, other = (B, Q) if s > 0 else (Q, B)
    o = [r["bot_id"], s, r["source"], p, n, r["fair"], mine, other]
    for h in (30, 300, 1800):
        jj = min(np.searchsorted(t, ts + h), len(t) - 1); v = (b[jj] + a[jj]) / 2 if a[jj] - b[jj] <= .0601 else np.nan; v = v if yes else 1 - v
        o.append(100 * (s * (v - p) - s * (1 if yes else -1) * (hd[jj] - hd[j])))
    R.append(o)
P = pd.DataFrame(R, columns="bot s cause p n fair mine other m30 m300 m1800".split()); P.to_pickle("latefills.pkl")
P["behind"] = 100 * (P.mine - P.p) * P.s  # cents our order lay behind the best real one on its side
U = {"v19","v19b","v21","v21b","v22","v22b","v25","v25b","v29","v29b"}; P["usual"] = P.bot.isin(U)
wm = lambda g, c: (g.n * g[c]).sum() / g.n[g[c].notna()].sum() if g[c].notna().any() else np.nan
for s in (1, -1):
    print("BUYS" if s > 0 else "SALES")
    for (us, c), g in P[P.s == s].groupby(["usual", "cause"]):
        print(f"  usual gap out={us!s:5s} {c:8s} {len(g):4d} fills, {g.n.sum():7.0f} shares | behind the best real order by {g.behind.median():+5.1f}c (90%: {g.behind.quantile(.9):+5.1f}), >1c behind {100*(g.behind>1.01).mean():3.0f}% | 30 s {wm(g,'m30'):+6.2f} 5 min {wm(g,'m300'):+6.2f} 30 min {wm(g,'m1800'):+6.2f}")
print()
for (bot), g in P[(P.cause == "late")].groupby("bot"):
    g1 = g[g.behind > 1.01]; g0 = g[g.behind <= 1.01]
    print(f"{bot:5s} late: {len(g):3d} fills | more than 1c behind the real best: {len(g1):3d}, worth {(g1.n*g1.m300).sum()/100:+7.1f}$ after 5 min | at the front: {len(g0):3d}, worth {(g0.n*g0.m300).sum()/100:+7.1f}$")

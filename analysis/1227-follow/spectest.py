"""Do wallets that won in earlier questions of a kind win in the next ones, and does buying the same thing W minutes later pay?   Everything known at the moment only: a question counts for a wallet once it is over.
import spectest; S = spectest.skill(T, EV); spectest.table(...)"""
import numpy as np, pandas as pd, sys
DAY = 86400.
def skill(T, EV, group="cat", least=20.):
    """trades of at least LEAST dollars with the record of their wallet at that moment: n questions over in the same group, t of its dollars, t of its returns, dollars won, dollars staked"""
    X = T[T.won.notna()].copy(); X["pn"] = X.usd * (X.won - X.c - X.fee) / X.c; g = EV.set_index("ev"); X["g"] = X.ev.map(g[group]).astype("category").cat.codes.astype("int16"); X["done"] = X.ev.map(g.done)
    e = X.groupby(["w", "g", "ev"], sort=False).agg(pn=("pn", "sum"), usd=("usd", "sum"), done=("done", "first")).reset_index().dropna(subset=["done"]).sort_values("done"); e["r"] = e.pn / e.usd.clip(lower=20); e["one"] = 1.
    for c, v in (("pn2", e.pn ** 2), ("r2", e.r ** 2)): e[c] = v
    C = e.groupby(["w", "g"])[["one", "pn", "pn2", "r", "r2", "usd"]].cumsum(); C.columns = ["n", "P", "P2", "R", "R2", "U"]; e = pd.concat([e[["w", "g", "done"]], C], axis=1).sort_values("done"); e["done"] = e.done.astype("float64") + 1
    Y = X[X.usd >= least].sort_values("ts"); Y["ts"] = Y.ts.astype("float64"); Y = pd.merge_asof(Y, e, left_on="ts", right_on="done", by=["w", "g"], suffixes=("", "_")); Y["n"] = Y.n.fillna(0)
    for a, s, s2 in (("tp", "P", "P2"), ("tr", "R", "R2")): sd = np.sqrt((Y[s2] / Y.n - (Y[s] / Y.n) ** 2).clip(lower=1e-9) * Y.n / (Y.n - 1).clip(lower=1)); Y[a] = np.where(Y.n >= 3, Y[s] / Y.n / sd * np.sqrt(Y.n), np.nan)
    return Y
def follow(S, T, wait=5., stake=20., most=200., lo=.03, hi=.95, within=1.):
    """S: signals (trades). The first one of a side of a market is followed at the price of the next taker's trade on that side, WAIT minutes later at the earliest"""
    f = S[(S.c >= lo) & (S.c <= hi)].sort_values("ts").drop_duplicates(["ev", "mk", "side"])[["ev", "mk", "side", "ts", "c", "won", "fee", "w", "g"]].copy(); f["at"] = f.ts + 60. * wait; f = f.sort_values("at")
    t = T[T.ev.isin(f.ev.unique())][["ev", "mk", "side", "ts", "c", "fee"]].copy(); t["ts"] = t.ts.astype("float64"); t = t.sort_values("ts"); r = pd.merge_asof(f, t, left_on="at", right_on="ts", by=["ev", "mk", "side"], direction="forward", tolerance=within * DAY, suffixes=("", "_f"))
    r = r[r.c_f.notna() & (r.c_f >= lo) & (r.c_f <= hi)].copy(); r["stake"] = np.minimum(stake, most * r.c_f); r["pn"] = r.stake * (r.won - r.c_f - r.fee_f) / r.c_f; r["own"] = np.minimum(stake, most * r.c) * (r.won - r.c - r.fee) / r.c; return r
def line(name, r, EV):
    if len(r) < 5: return f"{name}: {len(r)} buys"
    q = r.groupby("ev").pn.sum(); w = r.pn.groupby((r.ts // (7 * DAY))).sum(); days = (r.ts.max() - r.ts.min()) / DAY + 1; t = lambda s: s.mean() / s.std() * len(s) ** .5 if len(s) > 2 else 0
    return f"{name}: {len(r):5d} buys, {len(q):4d} questions, they paid {r.c.mean():.2f} we {r.c_f.mean():.2f}, they {100 * r.own.sum() / r.stake.sum():+4.0f}% we {100 * r.pn.sum() / r.stake.sum():+4.0f}% = ${r.pn.sum():+6.0f} (${r.pn.sum() / days:+.1f} a day), t {t(q):+.1f} by question {t(w):+.1f} by week, weeks up {(w > 0).sum()} down {(w <= 0).sum()}"

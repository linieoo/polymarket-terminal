"""the first cheap trade of a side (Kalshi's price a minute old says 4c cheap): is it still cheap by the price of the same minute / of a minute later, and what became of it?"""
import pandas as pd, numpy as np
K = ["slug", "l", "yes", "ts", "c", "size", "w"]
get = lambda f: pd.read_pickle(f)
A = get("all.pkl"); A["n"] = A.groupby(K).cumcount(); K2 = K + ["n"]
for f, nm in (("all0.pkl", "e0"), ("all-60.pkl", "e1")):
    B = get(f); B["n"] = B.groupby(K).cumcount(); A = A.merge(B[K2 + ["e", "f"]].rename(columns={"e": nm, "f": "f" + nm}), on=K2, how="left")
A = A[(A.c > .02) & (A.c < .97) & A.won.notna() & (A.ts < A.close) & (A.high - A.low <= .1)].sort_values("ts")
def cap(y, usd=20.):
    y = y.assign(u=y["size"] * y.c); cum = y.groupby(["slug", "l", "yes"]).u.cumsum(); y["take"] = np.clip(usd - (cum - y.u), 0, y.u); y = y[y["take"] > 0].copy(); y["pn"] = y["take"] / y.c * y.pnl; return y
def show(n, b):
    if len(b): s = b.groupby(["slug", "l", "yes"]).pn.sum(); d = b.groupby("k").pn.sum(); print(f"   {n:44s} {len(s):4d} sides, ${b['take'].sum():6.0f}, {b.pn.sum():+6.0f} ({100 * b.pn.sum() / b['take'].sum():+4.0f}%), t {d.mean() / d.std() * len(d) ** .5:+.1f}, won {100 * (s > 0).mean():.0f}%")
for g in ("rain", "gas", "ships", "rotten"):
    x = cap(A[(A.g == g) & (A.e >= .04)]); print("===", g); show("all, at once", x)
    show("a minute later still 4c cheap by Kalshi", x[x.e1 >= .04]); show("a minute later 0-4c", x[(x.e1 < .04) & (x.e1 >= 0)]); show("a minute later 0-10c too dear", x[(x.e1 < 0) & (x.e1 >= -.1)]); show("a minute later 10c+ too dear", x[x.e1 < -.1]); show("no price a minute later", x[x.e1.isna()])
    y = cap(A[(A.g == g) & (A.e >= .04) & (A.e0 >= .04)]); show("cheap by the old and by the same minute's price", y)
    q = x[x["take"] > 0]; m = q.fe1 - q.f; print("   Kalshi's move in the two minutes around the trade: middle", round(100 * np.average(m.dropna(), weights=q.loc[m.dropna().index, "take"]), 1), "c;", " moves over 20c against us:", (m < -.2).sum(), "of", len(m), ", for us:", (m > .2).sum())

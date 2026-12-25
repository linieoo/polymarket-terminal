"""All offers and all early sales 22 Dec 04:33 to 25 Dec 18:30 UTC together, with today's part apart."""
import json, numpy as np, pandas as pd
X = pd.read_pickle("all.pkl"); N = pd.read_pickle("noon/fills.pkl"); W = {**json.load(open("/home/user/slowcheck/results.json")), **json.load(open("results.json")), **json.load(open("noon/results.json"))}
N["fee1"] = N.fee / N.n; N["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(N.slug, N.yes)]
last = X.ts.max(); print("first part until", pd.to_datetime(last, unit="ms"))
A = N[(N.act == "BUY") & (N.liq == "taker") & N.won.notna() & (N.ts > last)].copy(); A["b5"] = A.ts // 300000; A = A.sort_values("ts").drop_duplicates(["slug", "yes", "b5"]); A["side"] = np.where(A.p >= .5, "leading", "behind"); A["c"] = 100 * (A.won - A.p - A.fee1); A["gap"] = 100 * (A.fair - A.p - A.fee1); A["T"] = A["T"].astype(float); A["T"] = np.where(A["T"] > 1e11, A["T"] / 1000, A["T"]); A["part"] = "today"
X["part"] = "before"; Z = pd.concat([X, A[[c for c in X.columns if c in A.columns]]], ignore_index=True); Z["day"] = pd.to_datetime(Z["T"] - 5 * 3600, unit="s").dt.strftime("%d %b"); Z.to_pickle("five.pkl")
def j(g):
    m = g.c.mean(); se = np.sqrt(((g.c - m).groupby(g["T"]).sum() ** 2).sum()) / len(g); return f"{len(g):5d} buys {g['T'].nunique():3d} ends {m:+5.1f}c (+-{se:3.1f}, t {m/se if se else 0:+.1f}) = {g.c.sum()/(g.p+g.fee1).sum():+6.1f}%"
for s in ("leading", "behind"):
    q = Z[(Z.side == s) & (Z.kind != "15m")]; print(f"\n{s}: all five days {j(q)} | since 8:30 AM today {j(q[q.part == 'today'])}")
    for k in ("1h", "4h", "strikes", "noon", "1d", "daily"):
        g = q[q.kind == k]
        if len(g) > 8: print(f"   {k:8s} {j(g)}")
# one draw per end, equal weights: what an hour brought
for s in ("leading", "behind"):
    q = Z[(Z.side == s) & (Z.kind.isin(["1h", "strikes", "4h"])) & (Z["T"] > 1797980000)]; e = q.groupby("T").c.mean(); print(s, "mean of the ends", round(e.mean(), 1), "+-", round(e.std() / np.sqrt(len(e)), 1), len(e), "ends; ends up", f"{(e > 0).mean():.0%}")
# early sales
F = pd.read_pickle("fills.pkl"); F["part"] = "28 h"; N["part"] = "today"; S = pd.concat([F[(F.act == "SELL") & (F.ts >= 1798103580000)], N[(N.act == "SELL") & (N.ts > F.ts.max())]]); S["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(S.slug, S.yes)]; S = S[S.won.notna() & (S.liq == "taker")]; S["c"] = 100 * (S.p - S.fee / S.n - S.won); S["b5"] = S.ts // 300000
def k(g):
    m = np.average(g.c, weights=g.n); e = ((g.c - m) * g.n).groupby(g["T"]).sum(); return f"{len(g):5d} sales {g['T'].nunique():3d} ends {m:+5.1f}c a share (+-{np.sqrt((e**2).sum())/g.n.sum():.1f}) against holding"
for p, g in S.groupby("part"): print(p, k(g))
one = S.sort_values("ts").drop_duplicates(["slug", "yes", "b5"]).copy(); one["n"] = 1.; print("every sale once:", {p: k(g) for p, g in one.groupby("part")}, "| both", k(one)); one.to_pickle("sales_one.pkl")

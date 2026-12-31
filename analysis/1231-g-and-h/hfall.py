"""h3b's fall since its peak: which bets lost, how thin were they, how far ahead was the side when bought?  And the same bets' kind before."""
import pandas as pd, numpy as np, sys
sys.path.insert(0, "/home/user/r31"); from hall import X
M = pd.concat([pd.read_csv(f, header=None, names="t o h l c v".split()) for f in ("/home/user/audit/d/alltrades1226/min-BTC.csv.gz", "/home/user/r30/d/min-BTC.csv.gz", "/home/user/r31/d/min-BTC.csv.gz")]).drop_duplicates("t", keep="last").sort_values("t").set_index("t")
X["o"] = X["T"].map(M.o); X["at"] = [M.c.get(int(t / 1000) // 60 * 60 - 60, np.nan) for t in X.t]; X["lead"] = 1e4 * np.log(X["at"] / X.o) * np.where(X.yes, 1, -1); X["left_m"] = (X["T"] + 3600 - X.t / 1000) / 60; X["day"] = pd.to_datetime(X["T"] - 18000, unit="s").dt.strftime("%m-%d")
h = X[X.bot == "h3b"].sort_values("t"); e = h.pnl.cumsum(); pk = e.idxmax(); print("h3b peak", round(e.max()), "at", pd.to_datetime(h.loc[pk].t - 18000000, unit="ms"), "now", round(e.iloc[-1])); late = h[h.t > h.loc[pk].t]
print("since the peak:", len(late), "bets, lost", (late.pnl < 0).sum(), "prices said", round((1 - late.paid).sum(), 1), "lost; sum", round(late.pnl.sum()))
for n, x in (("since the peak", late), ("before the peak", h[h.t <= h.loc[pk].t])):
    print("==", n)
    for c, q in (("gap", [-1, .035, .05, 1]), ("left_m", [0, 30, 45, 51]), ("lead", [-99, 5, 10, 20, 500]), ("paid", [0, .55, .6, .7, 1])):
        print("  by", c, " | ".join(f"{k.left}-{k.right}: {len(v)} bets, won {(v.pnl > 0).sum()} (prices said {v.paid.sum():.1f}), {v.pnl.sum():+.0f}" for k, v in x.groupby(pd.cut(x[c], q), observed=True)))
print(late[["day", "T", "yes", "paid", "cost", "gap", "left_m", "lead", "pnl"]].assign(hour=lambda d: pd.to_datetime(d["T"] - 18000, unit="s").dt.strftime("%d %I%p")).drop(columns=["T", "day"]).round(3).to_string(index=False))
X.to_pickle("/home/user/r31/out/hx.pkl")

import pandas as pd, numpy as np, glob
B = pd.concat([pd.read_csv(f).assign(run=f.split("buys-")[1][:15]) for f in sorted(glob.glob("/home/user/ad/analysis/1221/buys-*.csv.gz"))], ignore_index=True)
B = B.dropna(subset=["ask"])
B["ret"] = B.won / B.ask - 1 - 0.05 * (1 - B.ask)
B["pnl"] = B.usd * B.ret
P2 = 1797670800000  # 19 Dec 09:00 UTC
B["per"] = np.where(B.ts < P2, "P1", "P2")
print(len(B), pd.to_datetime(B.ts.min(), unit="ms"), pd.to_datetime(B.ts.max(), unit="ms"))
rows = []
for bot, g in B.groupby("bot"):
    r = {"bot": bot}
    for p in ("P1", "P2"):
        x = g[g.per == p]
        w = x.groupby("window").pnl.sum()
        r[p + "_win"] = len(w); r[p + "_buys"] = len(x); r[p + "_usd"] = round(float(x.usd.sum()), 0)
        r[p + "_pnl"] = round(x.pnl.sum(), 0); r[p + "_t"] = round(w.mean() / (w.std() / np.sqrt(len(w))), 2) if len(w) > 2 else None
        r[p + "_won"] = round(x.won.mean(), 3) if len(x) else None; r[p + "_ask"] = round(x.ask.mean(), 3) if len(x) else None
    w = g.groupby("window").pnl.sum()
    r["all_pnl"] = round(w.sum(), 0); r["all_t"] = round(w.mean() / (w.std() / np.sqrt(len(w))), 2) if len(w) > 2 else None
    rows.append(r)
print(pd.DataFrame(rows).sort_values("all_pnl", ascending=False).to_string(index=False))
B.to_pickle("B.pkl")

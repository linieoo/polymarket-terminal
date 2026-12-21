import pandas as pd, numpy as np
B = pd.read_pickle("B.pkl"); F = pd.read_pickle("F1.pkl")
F = F[F.spot_src == "chainlink"].dropna(subset=["spot_lead"])
F["gap"] = F.spot_lead - F.spot
B = B[(B.per == "P1") & B.bot.str.startswith("a1")].copy()
B["start"] = B.window.str.rsplit("-", n=1).str[1].astype(int)
for c in ("ts","ask","won","ret","pnl"):
    if c in B: B[c]=pd.to_numeric(B[c], errors="coerce")
B["ts"]=B.ts.astype("int64"); F["ts"]=F.ts.astype("int64")
B["window"]=B.window.astype(object); F["window"]=F.window.astype(object)
B = B.sort_values("ts"); F = F.sort_values("ts")
J = pd.merge_asof(B, F[["ts", "window", "gap", "sd", "mean", "k", "up_mid"]].rename(columns={"sd": "fsd"}), on="ts", by="window", direction="nearest", tolerance=1500)
J["side"] = np.where(J.outcome == "Up", 1, -1); J["sg"] = J.gap * J.side
J = J.dropna(subset=["sg"]).drop_duplicates(["window", "ts", "outcome"])
print("buys joined", len(J), "mean signed gap", J.sg.mean().round(2), "against", (J.sg < 0).mean().round(3))
for lo, hi in ((0, 1), (.5, .8)):
    x = J[(J.ask >= lo) & (J.ask <= hi)]
    x = x.assign(b=pd.cut(x.sg, [-1e9, -10, -5, -2, 0, 2, 5, 10, 1e9]))
    g = x.groupby("b", observed=True)
    print(lo, hi); print(pd.DataFrame({"n": g.size(), "win": g.window.nunique(), "ret": g.ret.mean().round(3), "won": g.won.mean().round(3), "ask": g.ask.mean().round(3)}).T.to_string())
    for nm, m in (("against", x.sg < -2), ("with", x.sg > 2)):
        w = x[m].groupby("window").ret.mean()
        print("  ", nm, "per-window mean ret", w.mean().round(3), "t", (w.mean() / (w.std() / len(w) ** .5)).round(2), "n", len(w))

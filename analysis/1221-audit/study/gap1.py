import pandas as pd, numpy as np
B = pd.read_pickle("B.pkl")
B["side"] = np.where(B.outcome == "Up", 1, -1)
print(B[["cl_gap", "spot_lead", "dist", "secs_left"]].describe().round(2).to_string())
B["sg"] = B.cl_gap * B.side
fam = {"a1 family": ["a1", "a1fav", "a1ff", "a1fe", "a1fv8", "a1fv10", "a1fm8", "a1f1", "a1fcb", "a1fdl"], "safe": ["s1", "s2", "s3"], "locks": ["l1", "l1b", "l2", "l3"]}
for nm, bots in fam.items():
    for per in ("P1", "P2"):
        x = B[B.bot.isin(bots) & (B.per == per)].dropna(subset=["sg"]).drop_duplicates(["window", "ts", "outcome"])
        print(nm, per, "n", len(x), "mean signed gap $%.2f" % x.sg.mean(), "share against %.2f" % (x.sg < 0).mean())
        x = x.assign(b=pd.cut(x.sg, [-1e9, -10, -5, -2, 0, 2, 5, 10, 1e9]))
        g = x.groupby("b", observed=True)
        print(pd.DataFrame({"n": g.size(), "win": g.window.nunique(), "ret": g.ret.mean().round(3), "won": g.won.mean().round(3), "ask": g.ask.mean().round(3)}).T.to_string())

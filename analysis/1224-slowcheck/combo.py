"""Live buys since 22 Dec, held to the end instead of sold early, by side and gap: what each choice made per dollar for the slow bots (each bot's own fills)."""
import json, gzip, orjson, numpy as np, pandas as pd
B = pd.read_pickle("/home/user/slowcheck/fills.pkl"); B = B[B.won.notna()]; B["side"] = np.where(B.p >= .5, "leader", "behind")
def j(g):
    pnl = g.n * (g.won - g.p - g.fee); put = (g.n * g.p).sum(); r = pnl.sum() / put; u = (pnl - r * g.n * g.p).groupby(g["T"]).sum(); return f"{len(g):5d} buys ${put:7.0f} {100*r:+6.1f}% (+-{100*np.sqrt((u**2).sum())/put:4.1f}) = ${pnl.sum():+6.0f}"
for nm, bots in (("v10 v10s v11", ["v10", "v10s", "v11"]), ("v17 v28 v30-v33", ["v17", "v28", "v30", "v31", "v32", "v33"]), ("v9 v9s v15", ["v9", "v9s", "v15"]), ("v8 v8w", ["v8", "v8w"])):
    g = B[B.bot.isin(bots)]; print(nm, "all held to the end:", j(g))
    for kd in ("15m", "1h", "4h", "strikes", "noon"):
        for s in ("leader", "behind"):
            h = g[(g.kind == kd) & (g.side == s)]
            if len(h) > 25: print(f"   {kd:8s}{s:7s} {j(h)}")

import numpy as np, pandas as pd
P = pd.read_pickle("pastside.pkl"); P["side"] = np.where(P.q >= .5, "leader", "behind"); P["cell"] = P["T"]
def j(g):
    r = g.pnl.sum() / g.put.sum(); u = (g.pnl - r * g.put).groupby(g.cell).sum(); return f"{len(g):5d} buys ${g.put.sum():7.0f} {100*r:+6.1f}% (+-{100*np.sqrt((u**2).sum())/g.put.sum():4.1f})"
print("21 Nov - 20 Dec, 1% fee, held or sold at fair; per dollar")
for rule in ("v17", "v28"):
    for kd in ("hourly windows", "4-hour windows", "noon", "hourly strikes"):
        for s in ("leader", "behind"):
            print(f"{rule} {kd:15s} {s:7s}", " | ".join(f"{t}: {j(g)}" for t in ("first", "late", "against", "hardest") for g in [P[(P.rule == rule) & (P.kind == kd) & (P.side == s) & (P.test == t)]] if len(g) > 20))

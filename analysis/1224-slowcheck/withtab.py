import numpy as np, pandas as pd
P = pd.read_pickle("with.pkl"); P["side"] = np.where(P.q >= .5, "leader", "behind")
for m in (1, 5, 15, 60): P[f"z{m}"] = P[f"r{m}"] / (P.sd * np.sqrt(m))
def j(g):
    if len(g) < 12: return f"{'':31s}"
    r = g.pnl.sum() / g.put.sum(); u = (g.pnl - r * g.put).groupby(g["T"]).sum(); return f"{len(g):4d} {g.pnl.sum()/30:+6.1f}$/d {100*r:+6.1f}% (±{100*np.sqrt((u**2).sum())/g.put.sum():4.1f})"
B = [-99, -1.5, -.5, .5, 1.5, 99]
for kd in ("hourly strikes", "4-hour windows", "hourly windows"):
    print("\n" + kd, "| buys of the 4c rule, held; the coin's move before the buy, + = toward our side, in normal deviations;  first | late | against | hardest")
    for m in (1, 5, 15, 60):
        for lo, hi in zip(B, B[1:]):
            g = P[(P.kind == kd) & (P[f"z{m}"] >= lo) & (P[f"z{m}"] < hi)]; print(f"  last {m:2d} min {lo:+5.1f} to {hi:+5.1f}: " + " | ".join(j(g[g.test == t]) for t in ("first", "late", "against", "hardest")))

import pandas as pd, numpy as np
P = pd.read_pickle("/home/user/slowcheck/pasthold.pkl"); P = P[P.rule == "4c"]; S = pd.read_pickle("/home/user/slowcheck/pastside.pkl")
def j(g):
    if len(g) < 12: return f"{len(g):4d} {'':30}"
    r = g.pnl.sum() / g.put.sum(); u = g.pnl.groupby(g["T"]).sum(); return f"{len(g):5d} {100 * r:+6.1f}% t {u.sum() / np.sqrt((u ** 2).sum()):+4.1f} ${g.pnl.sum() / 30:+5.1f}/d"
b = [0, .15, .3, .5, .7, .85, .98]
print("PAST MONTH 21 Nov-20 Dec, 4c under our price, held to the end; columns: first at every offer | 2 s late | against the last taker | hardest")
for kd in ("hourly strikes", "hourly windows", "4-hour windows", "noon"):
    g0 = P[P.kind == kd]
    for lo, hi in zip(b, b[1:]):
        g = g0[(g0.q >= lo) & (g0.q < hi)]; print(f"{kd:15} {lo:4.0%}-{hi:4.0%}", " | ".join(j(g[g.test == t]) for t in ("first", "late", "against", "hardest")))

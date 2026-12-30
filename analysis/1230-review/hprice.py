"""hourly Bitcoin windows, past trades: by the price of the share and by the gap (first print of a window in each cell), and by minutes left"""
import numpy as np, pandas as pd
from hgap import A, hedged
def cell(a, q0, q1, m0, m1, l0=4, l1=50): x = a[(a.left >= l0) & (a.left <= l1) & (a.q >= q0) & (a.q < q1) & (a.edge >= m0) & (a.edge < m1) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable").groupby("market").head(1); return x
def say(x): h = hedged(x); return f"{len(x):4d} {100 * h.mean():+5.1f}% (t{h.mean() / h.std() * len(x) ** .5:+4.1f}) raw{100 * (x.ret / x.q).mean():+6.1f}%" if len(x) > 9 else f"{len(x):4d}" + " " * 28
Q = [(.5, .55), (.55, .6), (.6, .7), (.7, .8), (.8, .9), (.9, .98)]; M = [(.02, .03), (.03, .05), (.05, .08), (.08, .15), (.05, .15)]
for name, L in A.items():
    for age in (1, 3):
        print("==", name, f"price {(0, 1, 2, 3, 5)[age]} s old;  gap:", *[f"{100 * a:.0f}-{100 * b:.0f}c".ljust(33) for a, b in M])
        for q in Q: print(f"  {q[0]:.2f}-{q[1]:.2f}  ", " | ".join(say(cell(L[age], *q, *m)) for m in M))
print()
for name, L in A.items():
    print("==", name, "gap 5c+ by minutes left:", " | ".join(f"{a}-{b} min {say(cell(L[1], .5, .98, .05, .15, a, b))}" for a, b in ((2, 4), (4, 7), (7, 12), (12, 20), (20, 30), (30, 40), (40, 50), (50, 58))))
    print("==", name, "gap 2-5c by minutes left:", " | ".join(f"{a}-{b} min {say(cell(L[1], .5, .98, .02, .05, a, b))}" for a, b in ((2, 4), (4, 7), (7, 12), (12, 20), (20, 30), (30, 40), (40, 50), (50, 58))))

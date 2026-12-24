import numpy as np, pandas as pd, sys
sys.path.insert(0, "/home/user/slowcheck")
from gaps import A, j
for kd in ("1h", "4h", "15m", "strikes"):
    for s in ("leader", "behind"):
        for c in ("btc", "eth", "sol", "xrp"):
            g = A[(A.kind == kd) & (A.side == s) & (A.coin == c)]
            if len(g) > 12: print(f"{kd:8s}{s:7s} {c} {j(g)}")
L = A[(A.kind.isin(["1h", "15m", "4h"])) & (A.side == "leader")]
for lo, hi in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1)):
    print(f"windows, leader at {100*lo:.0f}-{100*hi:.0f}c {j(L[(L.p >= lo) & (L.p < hi)])}")

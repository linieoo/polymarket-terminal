"""Leaders on the 53-hour tape: plain result with its scatter, by day, coin and price (from live53.pkl)."""
import numpy as np, pandas as pd
Z = pd.read_pickle("/home/user/slowcheck/live53.pkl"); Z["day"] = pd.to_datetime(Z["T"], unit="s", utc=True).dt.tz_convert("America/New_York").dt.strftime("%d")
def pl(P, c="raw"):
    if len(P) < 8: return f"{'-':>27s}"
    g = P.groupby("T")[[c, "put"]].sum(); r = g[c].sum() / g.put.sum(); return f"{P.buys.sum():4d} {100*r:+6.1f}% (+-{100*np.sqrt(((g[c]-r*g.put)**2).sum())/g.put.sum():4.1f}, {len(g):3d})"
for m in (.04, .02):
    for kd in ("15m", "1h", "4h", "strikes", "noon"):
        for s in ("leader", "behind"):
            B = Z[(Z.m == m) & (Z.kind == kd) & (Z.side == s)]
            print(f"{100*m:.0f}c {kd:8s}{s:7s} plain: " + " | ".join(f"{n}{' late' if l else ''} {pl(B[(B.x == x) & (B.late == l)])}" for n, x in (("sold", 0.), ("held", 9.)) for l in (0, 1)))
print()
B = Z[(Z.m == .04) & (Z.kind == "15m")]
for s in ("leader", "behind"):
    for by in ("day", "coin"):
        for g, h in B[B.side == s].groupby(by): print(f"4c 15m {s:7s}{g:4s} plain: " + " | ".join(f"{n}{' late' if l else ''} {pl(h[(h.x == x) & (h.late == l)])}" for n, x in (("sold", 0.), ("held", 9.)) for l in (0, 1)))

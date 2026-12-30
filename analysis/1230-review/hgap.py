"""linie's idea (30 Dec): should h3b bet more when the gap to the fair price is wider?  Past trades of real takers, hourly Bitcoin windows."""
import numpy as np, pandas as pd
S = {"Sep-17 Nov": "/home/user/audit/slow/oos-h-btc.pkl", "18 Nov-20 Dec": "/home/user/audit/slow/hc.pkl"}; A = {k: pd.read_pickle(f) for k, f in S.items()}
def ok(a, l0=7, l1=50, m=.02, top=.15): return a[(a.left >= l0) & (a.left <= l1) & (a.q >= .5) & (a.q <= .98) & (a.edge >= m) & (a.edge < top) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable")
hedged = lambda x: (x.ret - .91 * (x.ret - x.hret)) / x.q
if __name__ == "__main__":
    print("first print of a window inside each band of the gap, per dollar put in (direction of the coin taken out | raw)")
    for name, L in A.items():
        for age in (1, 3):
            row = []
            for lo, hi in ((.02, .03), (.03, .04), (.04, .05), (.05, .07), (.07, .10), (.10, .15)):
                x = ok(L[age], m=lo, top=hi).groupby("market").head(1); h = hedged(x); row.append(f"{100 * lo:.0f}-{100 * hi:.0f}c {len(x):4d} {100 * h.mean():+5.1f}% (t {h.mean() / h.std() * len(x) ** .5:+.1f}) raw {100 * (x.ret / x.q).mean():+5.1f}%")
            print(f"{name}, price {(0, 1, 2, 3, 5)[age]} s old: " + " | ".join(row))
    print("\nthe gap at h3b's own first buy (2c+), what came of it")
    for name, L in A.items():
        x = ok(L[1]).groupby("market").head(1); h = hedged(x); b = pd.cut(x.edge, [.02, .025, .03, .04, .05, .07, .15]); print(name, " | ".join(f"{k.left * 100:.1f}-{k.right * 100:.1f}c {len(g)} {100 * g.mean():+.1f}%" for k, g in h.groupby(b, observed=True)))

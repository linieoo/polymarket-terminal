"""h3b polished: stake by the gap with later additions, and from when on in the hour?  Same swings for all ($100 a day) so that the shapes compare."""
import numpy as np, pandas as pd
from hgap import A, ok
from hsize3 import first, topup, flat, kelly, line
def res(L, age, how, usd, m, l0, l1):
    X = ok(L[age], l0=l0, l1=l1, m=m); x, u = how(X, usd); d = (x["T"] // 86400).astype(int); al = range(int(L[1]["T"].min() // 86400), int(L[1]["T"].max() // 86400) + 1)
    h = (x.ret - .91 * (x.ret - x.hret)) / x.q * u; r = x.ret / x.q * u; H = h.groupby(d).sum().reindex(al, fill_value=0.); Z = r.groupby(d).sum().reindex(al, fill_value=0.); k = 100 / Z.std(); return u.sum(), 100 * h.sum() / u.sum(), H.mean() / H.std() * len(H) ** .5, H.mean() * k, Z.mean() * k, u.sum() / x.market.nunique()
C = {"h3b flat $250, 2c+": (first, flat(250), .02), "2c+ quarter Kelly, tops up": (topup, kelly(.25), .02), "3c+ quarter Kelly, tops up": (topup, kelly(.25), .03), "h9 5c+ quarter Kelly, one buy": (first, kelly(.25), .05), "5c+ quarter Kelly, tops up": (topup, kelly(.25), .05), "2c+ 0 at 1c..250 at 8c, tops up": (topup, line(.01, .08), .02)}
for n, (how, usd, m) in C.items():
    print("==", n)
    for l0, l1 in ((7, 50), (4, 50), (4, 45), (4, 40), (4, 35), (4, 30), (4, 25), (1, 50)):
        print(f"   {l0}-{l1} min left  ", " || ".join(f"{k[:6]} {(0, 1, 2, 3, 5)[a]} s: {v[1]:+4.1f}% (t{v[2]:+4.1f}) ${v[3]:+5.1f} a day hedged, {v[4]:+5.1f} raw, ${v[5]:3.0f}/window" for k, L in A.items() for a in (1, 3) for v in [res(L, a, how, usd, m, l0, l1)]))

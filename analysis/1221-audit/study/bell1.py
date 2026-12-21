"""How fast does the book follow the exchanges' nowcast? 100-250 ms books around each 5-min mark vs the 100 ms nowcast."""
import glob, json, numpy as np, pandas as pd
from pxlib import zread, D
tok = json.load(open(f"{D}/audit2/tokens.json")); short = {k[-10:]: v for k, v in tok.items()}
B = pd.concat([zread(p, dtype={"asset": str}) for p in sorted(glob.glob(f"{D}/audit2/bell-*.zst"))])
B["slug"] = B.asset.map(lambda a: (short.get(a) or [None])[0]); B = B[B.slug.fillna("").str.contains("-5m-")]
B["start"] = B.slug.str.rsplit("-", n=1).str[1].astype(int)
Z = np.load("px.npz"); a = int(Z["a"]); lead = Z["lead01"]; print("nowcast until", pd.to_datetime(a + len(lead) * 100, unit="ms"), "| books", len(B), pd.to_datetime(B.recv_ms.min(), unit="ms"), pd.to_datetime(B.recv_ms.max(), unit="ms"), B.slug.nunique())
B["left"] = B.start + 300 - B.recv_ms / 1000
print(B.assign(lb=pd.cut(B.left, [-80, -60, -30, -10, -3, 0, 3, 30, 60, 220, 300, 330, 360, 700])).groupby("lb", observed=True).agg(n=("left", "size"), w=("slug", "nunique"), b=("b1p", "median"), a=("a1p", "median")).to_string())
# 100 ms grid per window: opening 75 s
rows = []
for s, X in B.groupby("start"):
    X = X.sort_values("recv_ms"); mid = (X.b1p + X.a1p) / 2
    for lo, hi in ((300, 225), (60, 5)):
        Y = X[(X.left <= lo) & (X.left > hi)]
        if len(Y) < 100: continue
        t = np.arange(Y.recv_ms.min() // 100 * 100 + 100, Y.recv_ms.max(), 100)
        m = ((Y.b1p + Y.a1p) / 2).values[np.searchsorted(Y.recv_ms.values, t, side="right") - 1]
        i = (t - a) // 100; ok = i < len(lead); 
        if ok.sum() < 100: continue
        rows.append(pd.DataFrame({"s": s, "seg": lo, "t": t[ok], "m": m[ok], "L": lead[i[ok]]}))
if rows:
    R = pd.concat(rows); g = R.groupby(["s", "seg"])
    R["dL"] = g.L.diff(); R["dm"] = g.m.diff()
    print("segments", g.ngroups, "rows", len(R))
    for seg in (300, 60):
        X = R[R.seg == seg]; gg = X.groupby("s")
        c = []
        for lag in range(-10, 21):
            y = gg.dm.shift(-lag); ok = X.dL.notna() & y.notna(); c.append(round(np.corrcoef(X.dL[ok], y[ok])[0, 1], 3))
        print("seg", seg, "corr(nowcast change now, book change at lag x100 ms), -1.0 s .. +2.0 s"); print(dict(zip(range(-10, 21), c)))

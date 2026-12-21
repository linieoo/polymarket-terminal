import numpy as np, pandas as pd
F = pd.read_pickle("F5.pkl").dropna(subset=["pv", "mid", "p_model"])
y = F.up.values; e = 2e-3
lg = lambda p: np.log(p / (1 - p)); sg = lambda z: 1 / (1 + np.exp(-z)); ll = lambda p: -(y * np.log(p) + (1 - y) * np.log(1 - p))
m, p1, p2 = (np.clip(F[c].values, e, 1 - e) for c in ("mid", "p_model", "pv"))
S = {"book": m, "v1": p1, "v3": p2, "pool v1 .5": sg(.5 * lg(m) + .5 * lg(p1)), "pool v3 .5": sg(.5 * lg(m) + .5 * lg(p2)), "pool v3 .3": sg(.7 * lg(m) + .3 * lg(p2)), "book x1.1": sg(1.1 * lg(m)), "book x.9": sg(.9 * lg(m))}
L = pd.DataFrame({k: ll(v) for k, v in S.items()}); L["per"] = F.per.values; L["start"] = F.start.values; L["left"] = F.secs_left.values; L["s300"] = F.s300.values
L["tb"] = pd.cut(L.left, [5, 20, 40, 60, 120, 180, 240, 300]); names = list(S)
print(L.groupby(["per", "tb"], observed=True)[names].mean().round(4).to_string())
X = L[L.left > 60]
print(X.groupby("per")[names].mean().round(4).to_string())
# window-level significance of (book - pool)
for a, b in (("book", "v1"), ("book", "v3"), ("book", "pool v1 .5"), ("book", "pool v3 .5"), ("book", "pool v3 .3"), ("book", "book x1.1"), ("book", "book x.9")):
    for per in ("P1", "P2"):
        d = (X[a] - X[b])[X.per == per].groupby(X.start).mean(); print(a, "-", b, per, f"{d.mean():+.4f} t {d.mean() / d.std() * len(d) ** .5:+.2f} n {len(d)}")
X = X.assign(vb=pd.qcut(X.s300, 4)); print(X.groupby(["per", "vb"], observed=True)[names].mean().round(4).to_string())

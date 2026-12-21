import pandas as pd, numpy as np
from math import erf
F = pd.read_pickle("F1.pkl")
k = F.dropna(subset=["k_official"]).groupby("start").k_official.last()
F["final"] = F.start.map(lambda s: k.get(s + 300, np.nan)); F["K"] = F.start.map(k)
G = F.dropna(subset=["final", "K", "mean", "sd", "up_mid"]).copy()
G["win"] = (G.final >= G.K).astype(int)
cdf = np.vectorize(lambda x: 0.5 * (1 + erf(x / 2 ** 0.5)))
ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p))
eps = 1e-3
z = ((G["mean"] - G.K) / G.sd).values
y = G.win.values
G["tb"] = pd.cut(G.secs_left, [5, 20, 30, 45, 60, 90, 120, 180, 240, 300])
out = {}
for c in (1.0, 1.2, 1.35, 1.5, 1.7, 2.0):
    p = np.clip(cdf(z / c), eps, 1 - eps)
    G[f"c{c}"] = ll(p, y)
G["mid"] = ll(np.clip(G.up_mid.values, eps, 1 - eps), y)
print(G.groupby("tb", observed=True)[[c for c in G if c.startswith("c") and c[1].isdigit()] + ["mid"]].mean().round(4).assign(n=G.groupby("tb", observed=True).size()).to_string())
# same, busy vs calm
G["busy"] = G.s300 >= 8e-5
S = G[(G.secs_left > 60)]
print(S.groupby("busy")[[c for c in G if c.startswith("c") and c[1].isdigit()] + ["mid"]].mean().round(4).to_string())
# pooling with corrected model
lg = lambda p: np.log(p / (1 - p))
for c in (1.0, 1.5):
    p = np.clip(cdf(z / c), eps, 1 - eps); m = np.clip(G.up_mid.values, eps, 1 - eps)
    res = []
    for w in (0, .25, .5, .75, 1):
        q = 1 / (1 + np.exp(-(w * lg(m) + (1 - w) * lg(p))))
        res.append(ll(q, y)[G.secs_left.values > 60].mean())
    print("c", c, "weight of book 0,.25,.5,.75,1:", np.round(res, 4))

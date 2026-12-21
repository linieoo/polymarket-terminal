import pandas as pd, numpy as np
from math import erf
F = pd.read_pickle("F1.pkl")
k = F.dropna(subset=["k_official"]).groupby("start").k_official.last()
F["final"] = F.start.map(lambda s: k.get(s + 300, np.nan)); F["K"] = F.start.map(k)
G = F.dropna(subset=["final", "K", "mean", "sd", "up_mid", "spot_lead"]).copy()
G["win"] = (G.final >= G.K).astype(int)
cdf = np.vectorize(lambda x: 0.5 * (1 + erf(x / 2 ** 0.5)))
ll = lambda p, y: -(y * np.log(p) + (1 - y) * np.log(1 - p))
lg = lambda p: np.log(p / (1 - p)); sg = lambda x: 1 / (1 + np.exp(-x))
eps = 2e-3
op = np.clip((G.secs_left + 1.5) / 60, 0, 1)
G["mean2"] = G["mean"] + op * (G.spot_lead - G.spot)
# volatility: floor/mean reversion: s_eff^2 = a + b*sigma^2
y = G.win.values; m = np.clip(G.up_mid.values, eps, 1 - eps)
G["tb"] = pd.cut(G.secs_left, [5, 20, 30, 45, 60, 90, 120, 180, 240, 300])
G["ll_mid"] = ll(m, y)
def model(mean, a, b):
    s2 = a ** 2 + b * G.sigma ** 2
    sd = G.sd * np.sqrt(s2) / G.sigma
    return np.clip(cdf(((mean - G.K) / sd).values), eps, 1 - eps)
best = None
for mn in ("mean", "mean2"):
    for a in (0, 3e-5, 4e-5, 5e-5, 6e-5):
        for b in (0.5, 0.8, 1.0, 1.4):
            p = model(G[mn], a, b)
            l = ll(p, y); s = G.secs_left.values > 60
            lp = ll(sg(0.5 * lg(m) + 0.5 * lg(p)), y)
            print(mn, a, b, "all>60s", round(l[s].mean(), 4), "20-60s", round(l[(~s) & (G.secs_left.values > 20)].mean(), 4), "| pooled 50/50:", round(lp[s].mean(), 4), round(lp[(~s) & (G.secs_left.values > 20)].mean(), 4))
s = G.secs_left.values > 60
print("book", round(G.ll_mid[s].mean(), 4), round(G.ll_mid[(~s) & (G.secs_left.values > 20)].mean(), 4))

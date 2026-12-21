"""v2 model on the P1 features: vol from the tape (10 s returns over 5 and 25 min), spot = exchanges' nowcast."""
import pandas as pd, numpy as np
from scipy.stats import norm, t as tdist
F = pd.read_pickle("F1.pkl")
G = F[F.spot_src == "chainlink"].copy()
G["sec"] = ((G.ts - G.spot_age_ms) // 1000).astype(int)
tp = G.drop_duplicates("sec", keep="last").set_index("sec").spot.sort_index()
s = tp.reindex(range(tp.index.min(), tp.index.max() + 1)).ffill(limit=5)
x = np.log(s.values); n = len(x); t0 = s.index[0]
def rv(k, w):
    d = np.full(n, np.nan); d[k:] = (x[k:] - x[:-k]) ** 2 / k
    return pd.Series(d).rolling(w, min_periods=int(w * .7)).mean().values
r5, r25 = rv(10, 300), rv(10, 1500)
lv = -4.37 + .36 * np.log(r5) + .39 * np.log(r25)
G["v2"] = np.sqrt(np.exp(lv))[np.clip(G.sec.values - t0, 0, n - 1)]
k = F.dropna(subset=["k_official"]).groupby("start").k_official.last()
G["final"] = G.start.map(lambda q: k.get(q + 300, np.nan)); G["K"] = G.start.map(k)
G = G.dropna(subset=["final", "K", "mean", "sd", "spot_lead", "v2", "k"])
op = np.clip((G.secs_left + 1.5) / 60, 0, 1)
G["mean2"] = G["mean"] + op * (G.spot_lead - G.spot)
r = G.secs_left.values - 2.0
rest = np.clip(r + 1.5, 0, 60)
var = np.where(r > 60, r - 40, rest ** 3 / 10800)
G["sd2"] = np.sqrt((G.v2 * G.spot) ** 2 * var + 0.4 ** 2)
G["u2"] = (G.final - G.mean2) / G.sd2; G["u1"] = (G.final - G["mean"]) / G.sd
G["tb"] = pd.cut(G.secs_left, [5, 10, 20, 30, 45, 60, 90, 120, 180, 240, 300])
print(G.groupby("tb", observed=True).agg(n=("u2", "size"), sd1=("u1", "std"), sd2=("u2", "std"), k95_1=("u1", lambda z: np.mean(np.abs(z) > 1.96)), k95_2=("u2", lambda z: np.mean(np.abs(z) > 1.96)), k99_2=("u2", lambda z: np.mean(np.abs(z) > 2.576)), k35_2=("u2", lambda z: np.mean(np.abs(z) > 3.5))).round(3).to_string())
G["vb"] = pd.qcut(G.s300, 5)
print(G[G.secs_left > 60].groupby("vb", observed=True).agg(sd1=("u1", "std"), sd2=("u2", "std"), k95_2=("u2", lambda z: np.mean(np.abs(z) > 1.96))).round(3).to_string())
H = G.dropna(subset=["up_mid"]).copy(); y = (H.winner == "Up").astype(int).values
ll = lambda p: -(y * np.log(p) + (1 - y) * np.log(1 - p)); eps = 2e-3
lg = lambda p: np.log(p / (1 - p)); sg = lambda z: 1 / (1 + np.exp(-z))
m = np.clip(H.up_mid.values, eps, 1 - eps); z2 = ((H.mean2 - H.k) / H.sd2).values
p1 = np.clip(H.p_model.values, eps, 1 - eps); p2 = np.clip(norm.cdf(z2), eps, 1 - eps); p2t = np.clip(tdist.cdf(z2 * 1.12, 6), eps, 1 - eps)
for nm, mask in (("60-300", H.secs_left.values > 60), ("120-300", H.secs_left.values > 120), ("20-60", (H.secs_left.values <= 60) & (H.secs_left.values > 20))):
    print(nm, "book", ll(m)[mask].mean().round(4), "v1", ll(p1)[mask].mean().round(4), "v2", ll(p2)[mask].mean().round(4), "v2 t6", ll(p2t)[mask].mean().round(4), "| pooled v1 .5", ll(sg(.5 * lg(m) + .5 * lg(p1)))[mask].mean().round(4), "pooled v2 .5", ll(sg(.5 * lg(m) + .5 * lg(p2)))[mask].mean().round(4), ".3 model", ll(sg(.7 * lg(m) + .3 * lg(p2)))[mask].mean().round(4), ".7 model", ll(sg(.3 * lg(m) + .7 * lg(p2)))[mask].mean().round(4))
H["p2"] = p2; H.to_pickle("H1.pkl")

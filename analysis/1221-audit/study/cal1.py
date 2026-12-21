import pandas as pd, numpy as np
F = pd.read_pickle("F1.pkl")
k = F.dropna(subset=["k_official"]).groupby("start").k_official.last()
F["final"] = F.start.map(lambda s: k.get(s + 300, np.nan))
F["K"] = F.start.map(k)
G = F.dropna(subset=["final", "K", "mean", "sd"]).copy()
G["win"] = (G.final >= G.K).astype(int)
print("agree winner:", (G.win == (G.winner == "Up")).mean())
G["u"] = (G.final - G["mean"]) / G.sd
G["tb"] = pd.cut(G.secs_left, [0, 5, 10, 20, 30, 45, 60, 90, 120, 180, 240, 300])
r = G.groupby("tb", observed=True).agg(n=("u", "size"), mu=("u", "mean"), sd=("u", "std"), p95=("u", lambda x: np.mean(np.abs(x) > 1.96)), p99=("u", lambda x: np.mean(np.abs(x) > 2.576)), p3=("u", lambda x: np.mean(np.abs(x) > 3.5)))
print(r.round(3).to_string())
G["vb"] = pd.qcut(G.s300, 5)
print(G[G.secs_left > 60].groupby("vb", observed=True).agg(n=("u", "size"), sd=("u", "std"), p95=("u", lambda x: np.mean(np.abs(x) > 1.96))).round(3).to_string())
print(G[(G.secs_left <= 60) & (G.secs_left > 5)].groupby("vb", observed=True).agg(n=("u", "size"), sd=("u", "std"), p95=("u", lambda x: np.mean(np.abs(x) > 1.96))).round(3).to_string())
# model vs book brier / logloss where both exist
H = G.dropna(subset=["up_mid", "p_model"]).copy()
eps = 1e-4
for nm in ("p_model", "p_up", "up_mid"):
    p = H[nm].clip(eps, 1 - eps)
    H["ll_" + nm] = -(H.win * np.log(p) + (1 - H.win) * np.log(1 - p))
    H["br_" + nm] = (H.win - p) ** 2
print(H.groupby("tb", observed=True)[["ll_p_model", "ll_p_up", "ll_up_mid", "br_p_model", "br_p_up", "br_up_mid"]].mean().round(4).assign(n=H.groupby("tb", observed=True).size()).to_string())

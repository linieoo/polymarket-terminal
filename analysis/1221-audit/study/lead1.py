import pandas as pd, numpy as np
F = pd.read_pickle("F1.pkl")
k = F.dropna(subset=["k_official"]).groupby("start").k_official.last()
F["final"] = F.start.map(lambda s: k.get(s + 300, np.nan)); F["K"] = F.start.map(k)
G = F.dropna(subset=["final", "K", "mean", "sd", "spot_lead", "spot"]).copy()
G = G[G.spot_src == "chainlink"]
G["gap"] = G.spot_lead - G.spot
G["err"] = G.final - G["mean"]
print("gap sd", G.gap.std(), "err sd", G.err.std())
G["tb"] = pd.cut(G.secs_left, [5, 10, 20, 30, 45, 60, 90, 120, 180, 240, 300])
def f(g):
    b = (g.gap * g.err).sum() / (g.gap ** 2).sum()
    return pd.Series({"n": len(g), "slope": b, "corr": np.corrcoef(g.gap, g.err)[0, 1], "rmse_mean": np.sqrt((g.err ** 2).mean()), "rmse_corr": np.sqrt(((g.err - b * g.gap) ** 2).mean())})
print(G.groupby("tb", observed=True).apply(f).round(3).to_string())
# next second change of spot vs gap
G = G.sort_values(["start", "ts"])
G["d5"] = G.groupby("start").spot.shift(-5) - G.spot
G["m30"] = G.spot - G.groupby("start").spot.shift(30)
G["m60"] = G.spot - G.groupby("start").spot.shift(60)
H = G.dropna(subset=["d5"])
print("5 s ahead spot change on gap: slope", (H.gap * H.d5).sum() / (H.gap ** 2).sum(), "corr", np.corrcoef(H.gap, H.d5)[0, 1])
for m in ("m30", "m60"):
    H = G.dropna(subset=[m]); H = H[H.secs_left > 60]
    b = (H[m] * H.err).sum() / (H[m] ** 2).sum()
    print(m, "momentum slope on final-mean", round(b, 3), "corr", round(np.corrcoef(H[m], H.err)[0, 1], 3))

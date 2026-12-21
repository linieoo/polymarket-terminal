"""Maker's result per share on every market trade, by how far the trade price was from the fair price one second earlier."""
import numpy as np, pandas as pd
T = pd.read_pickle("T.pkl"); T = T[(T.ser == "5m") & (T.pb > 0) & (T.pb < 1)].copy()
F = pd.read_pickle("F5.pkl")
F["sec"] = (F.ts // 1000).astype(int)
F = F.drop_duplicates(["start", "sec"], keep="last")
lg = lambda p: np.log(p / (1 - p)); sg = lambda z: 1 / (1 + np.exp(-z)); e = 2e-3
m = np.clip(F.mid.values, e, 1 - e); p = np.clip(F.pv.values, e, 1 - e)
F["fp"] = sg(.5 * lg(m) + .5 * lg(p))
key = F.set_index(["start", "sec"])[["fp", "mid", "pv", "a1p", "b1p", "a1s", "b1s", "s300", "up"]]
def at(dt, cols):
    k = pd.MultiIndex.from_arrays([T.start.values, T.ts.values.astype(int) + dt]); return key[cols].reindex(k).values
T[["fp", "mid0", "pv0", "a1", "b1", "as1", "bs1", "s300", "up"]] = at(-1, ["fp", "mid", "pv", "a1p", "b1p", "a1s", "b1s", "s300", "up"])
for d in (1, 5, 30): T[f"m{d}"] = at(d, ["mid"])[:, 0]
# everything in Up coordinates: taker bought Up (+1) or sold Up (-1)
buyU = ((T.outcome == "Up") == (T.side.str[0] == "B")); T["q"] = np.where(buyU, 1, -1)
T["pu"] = np.where(T.outcome == "Up", T.price, 1 - T.price)
T = T.dropna(subset=["fp", "mid0", "up"])
T["mk"] = -T.q * (T.up - T.pu)                       # maker's settlement P&L per share (no fee)
T["edge_f"] = T.q * (T.pu - T.fp)                    # maker sold above / bought below fair by this much
T["edge_m"] = T.q * (T.pu - T.mid0); T["edge_v"] = T.q * (T.pu - T.pv0)
for d in (1, 5, 30): T[f"mk{d}"] = T.q * (T.pu - T[f"m{d}"])
T["per"] = np.where(T.ts < 1797670800, "P1", "P2")
T.to_pickle("T5.pkl")
print("trades joined", len(T), "windows", T.start.nunique())
def tab(g, X):
    a = X.groupby(g, observed=True).apply(lambda v: pd.Series({"n": len(v), "shM": v["size"].sum() / 1e6, "mk_c": 100 * np.average(v.mk, weights=v["size"]), "mk1": 100 * np.average(v.mk1.fillna(0), weights=v["size"]), "mk5": 100 * np.average(v.mk5.fillna(0), weights=v["size"]), "mk30": 100 * np.average(v.mk30.fillna(0), weights=v["size"]),
        "t": (lambda w: w.mean() / w.std() * len(w) ** .5)((v.mk * v["size"]).groupby(v.start).sum())}), include_groups=False)
    return a.round(2)
bins = [-1, -.05, -.03, -.02, -.01, -.005, 0, .005, .01, .015, .02, .03, .05, .1, 1]
X = T[(T.left > 20)]
for nm in ("edge_f", "edge_m", "edge_v"):
    print(nm); print(tab(pd.cut(X[nm], bins), X).to_string())
for per in ("P1", "P2"):
    Y = X[X.per == per]; print(per, "edge_f"); print(tab(pd.cut(Y.edge_f, bins), Y)[["n", "shM", "mk_c", "mk1", "mk30", "t"]].to_string())

import pandas as pd, numpy as np
from scipy.optimize import minimize
F = pd.read_pickle("F1.pkl")
G = F[F.spot_src == "chainlink"].copy()
G["sec"] = ((G.ts - G.spot_age_ms) // 1000).astype(int)
t = G.drop_duplicates("sec", keep="last").set_index("sec").spot.sort_index()
s = t.reindex(range(t.index.min(), t.index.max() + 1)).ffill(limit=5)
x = np.log(s.values)
n = len(x)
def rv(k, w):
    d = np.full(n, np.nan); d[k:] = (x[k:] - x[:-k]) ** 2 / k
    return pd.Series(d).rolling(w, min_periods=int(w * .7)).mean().values
X = {"1_60": rv(1, 60), "1_300": rv(1, 300), "5_60": rv(5, 60), "10_300": rv(10, 300), "10_1500": rv(10, 1500), "30_1500": rv(30, 1500)}
half = n // 2
def fut(h):
    d = np.full(n, np.nan); d[:-h] = (x[h:] - x[:-h]) ** 2 / h
    return d
for h in (60, 150, 300):
    y = fut(h)
    print("horizon", h)
    for nm, cols in (("const", []), ("1_300 only (scale)", ["1_300"]), ("60+300 (v1)", ["1_60", "1_300"]), ("10_300", ["10_300"]), ("10_300+10_1500", ["10_300", "10_1500"]), ("1_60+10_300+10_1500", ["1_60", "10_300", "10_1500"]), ("5_60+10_300+30_1500", ["5_60", "10_300", "30_1500"])):
        M = np.column_stack([np.ones(n)] + [np.log(X[c]) for c in cols])
        ok = ~np.isnan(M).any(1) & ~np.isnan(y)
        def nll(b, m):
            lv = M[m] @ b
            return np.mean(0.5 * lv + 0.5 * y[m] / np.exp(lv))
        tr = ok & (np.arange(n) < half); te = ok & (np.arange(n) >= half)
        b0 = np.zeros(M.shape[1]); b0[0] = np.log(np.nanmean(y)) if len(cols) == 0 else 0.4
        if len(cols): b0[1:] = 1 / len(cols)
        r = minimize(nll, b0, args=(tr,), method="Nelder-Mead", options={"maxiter": 4000, "xatol": 1e-4, "fatol": 1e-7})
        if nm.startswith("60"):
            v1 = 0.5 * X["1_60"] + 0.5 * X["1_300"]
            m = te & ~np.isnan(v1)
            print("   v1 as is, test nll", round(np.mean(0.5 * np.log(v1[m]) + 0.5 * y[m] / v1[m]), 4), " x1.8:", round(np.mean(0.5 * np.log(1.8 * v1[m]) + 0.5 * y[m] / (1.8 * v1[m])), 4))
        print("  ", nm, "coef", np.round(r.x, 2), "train", round(r.fun, 4), "test", round(nll(r.x, te), 4))

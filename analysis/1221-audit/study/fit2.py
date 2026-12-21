"""Fit the variance model on some periods, score on the others. NLL of a t-distribution with fitted df."""
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
D = pd.read_pickle("fitD.pkl")
D = D[(D.h >= 30) & (D.t % 15 == 0)]
D["v1"] = .5 * D["1_60"] + .5 * D["1_300"]
D["hod"] = (D.t // 3600) % 24
D["dow"] = ((D.t // 86400) + 4) % 7
Y = D.e2.values; W = (D.px.values ** 2) * D.w.values
hr = D.hod.values
SETS = {"const": [], "v1 scaled": ["v1"], "10_300": ["10_300"], "10_300+10_1500": ["10_300", "10_1500"], "+10_5400": ["10_300", "10_1500", "10_5400"],
        "10_120+1500+5400": ["10_120", "10_1500", "10_5400"], "1_60+10_300+1500+5400": ["1_60", "10_300", "10_1500", "10_5400"],
        "10_300+30_1500+30_5400": ["10_300", "30_1500", "30_5400"], "+hour": ["10_300", "10_1500", "10_5400", "H"]}
def nllf(th, M, y, w, idx=None):
    nu = 2.05 + np.exp(th[-1]); e0 = th[-2] ** 2
    lv = M @ th[:-2]
    s2 = np.exp(np.clip(lv, -30, -10)) * w + e0
    q = y * y / s2 / (nu - 2)
    return np.mean(-(gammaln((nu + 1) / 2) - gammaln(nu / 2)) + .5 * np.log((nu - 2) * np.pi * s2) + (nu + 1) / 2 * np.log1p(q))
def design(cols, D):
    c = [np.ones(len(D))]
    for k in cols:
        if k == "H":
            c += [np.sin(2 * np.pi * D.hod / 24), np.cos(2 * np.pi * D.hod / 24), np.sin(4 * np.pi * D.hod / 24), np.cos(4 * np.pi * D.hod / 24)]
        else: c.append(np.log(D[k].values))
    return np.column_stack(c)
for trn, tst in ((("P0", "P1"), ("P2",)), (("P2",), ("P0", "P1"))):
    a = D.per.isin(trn).values; b = D.per.isin(tst).values
    print("fit on", trn, "score on", tst)
    base = nllf(np.array([0., 1., .4, np.log(4)]), np.column_stack([np.zeros(len(D)), np.log(D.v1)])[b], Y[b], W[b])
    print(f"   v1 as is (t6)                 test {base:.4f}")
    v2 = nllf(np.array([-4.37, .36, .39, .4, np.log(4)]), design(["10_300", "10_1500"], D)[b], Y[b], W[b])
    print(f"   v2 as is (t6)                 test {v2:.4f}")
    for nm, cols in SETS.items():
        M = design(cols, D); k = M.shape[1]
        th0 = np.concatenate([[(-19.5 if not cols else -4.4)], [0.75 / max(1, len([c for c in cols if c != 'H']))] * (len([c for c in cols if c != 'H'])), [0.] * (4 if "H" in cols else 0), [.4, np.log(4)]])
        r = minimize(nllf, th0, args=(M[a], Y[a], W[a]), method="Powell", options={"maxiter": 60, "xtol": 1e-3, "ftol": 1e-6})
        print(f"   {nm:26s} train {r.fun:.4f} test {nllf(r.x, M[b], Y[b], W[b]):.4f}  coef {np.round(r.x[:-2], 2)} e0 {abs(r.x[-2]):.2f} df {2.05 + np.exp(r.x[-1]):.1f}")

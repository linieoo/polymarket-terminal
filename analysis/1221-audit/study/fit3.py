import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
D = pd.read_pickle("fitD.pkl"); D = D[(D.h >= 30) & (D.t % 30 == 0)]
Y = D.e2.values; W = (D.px.values ** 2) * D.w.values
cols = ["1_60", "10_300", "10_1500", "10_5400"]
def nllf(th, M, y, w):
    nu = 2.05 + np.exp(th[-1]); lv = M @ th[:-1]; s2 = np.exp(np.clip(lv, -30, -10)) * w + .05
    q = y * y / s2 / (nu - 2)
    return np.mean(-(gammaln((nu + 1) / 2) - gammaln(nu / 2)) + .5 * np.log((nu - 2) * np.pi * s2) + (nu + 1) / 2 * np.log1p(q))
def fit(cols, tr):
    L = [np.log(D[c].values) for c in cols]; mu = [l.mean() for l in L]
    M = np.column_stack([np.ones(len(D))] + [l - m for l, m in zip(L, mu)])
    m = D.per.isin(tr).values
    r = minimize(nllf, np.array([-19.3] + [.8 / len(cols)] * len(cols) + [1.0]), args=(M[m], Y[m], W[m]), method="L-BFGS-B")
    c0 = r.x[0] - sum(b * m_ for b, m_ in zip(r.x[1:-1], mu))
    sc = {p: round(nllf(r.x, M[(D.per == p).values], Y[(D.per == p).values], W[(D.per == p).values]), 4) for p in ("P0", "P1", "P2")}
    return r, c0, sc
for cs in (["10_300", "10_1500"], ["1_60", "10_300", "10_1500"], cols, ["1_60", "1_300", "10_1500", "10_5400"], ["5_60", "10_300", "10_1500", "10_5400"], ["1_60", "10_300", "10_5400"], ["1_60", "10_5400"]):
    for tr in (("P0", "P1"), ("P2",), ("P0", "P1", "P2")):
        r, c0, sc = fit(cs, tr)
        print(cs, "fit", "+".join(tr), "c0", round(c0, 2), "b", np.round(r.x[1:-1], 2), "sum", round(r.x[1:-1].sum(), 2), "df", round(2.05 + np.exp(r.x[-1]), 1), "| nll", sc)

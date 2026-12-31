"""h9small.py with whole days drawn at random (2,000 times): the 111 days hold only eight separate fortnights."""
import h9small as H, numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor
D = ((H.X["T"].values - 18000) // 86400).astype(int); DAYS = [np.flatnonzero(D == d) for d in np.unique(D)]
def job(a):
    name, dear, miss, start, days = a; g = np.random.default_rng(7); q0, e, w = np.minimum(H.X.q.values + dear, .995), H.X.edge.values, H.X.won.values.astype(float); o = []
    for _ in range(2000):
        ix = np.concatenate([DAYS[i] for i in g.integers(len(DAYS), size=days)]); ix = ix[g.random(len(ix)) >= miss]; o.append(H.path(q0[ix], e[ix], w[ix], start, "kelly", .25))
    R = np.array(o); return dict(case=name, start=start, days=days, broke=100 * np.mean(R[:, 0] < 4.5), lower=100 * np.mean(R[:, 0] < start), low5=np.quantile(R[:, 0], .05), middle=np.median(R[:, 0]), high5=np.quantile(R[:, 0], .95), doubled=100 * np.mean(R[:, 0] >= 2 * start), half=100 * np.mean(R[:, 1] < start / 2))
if __name__ == "__main__":
    J = [(n, d, m, s, k) for n, d, m in (("as tested", 0, 0), ("2c dearer, 1/3 missed", .02, 1 / 3), ("3c dearer (h9's pace on paper so far)", .03, .0)) for s in (20, 50, 100) for k in (14, 30)]
    with ProcessPoolExecutor(4) as ex: print(pd.DataFrame(list(ex.map(job, J))).round(0).to_string(index=False))
    x = H.X; r = x.won - x.q - H.FEE(x.q); print("return per dollar:", [(c, round(100 * (r - c / 100).sum() / (x.q + c / 100).sum(), 1)) for c in (0, 1, 2, 3, 4)])

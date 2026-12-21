"""Loss rate of 'the leader at z >= x' for every 5m and 15m window of the week (prices only, no book needed), first moment inside the slice."""
import numpy as np, pandas as pd
off = pd.read_pickle("off.pkl").dropna(); off["start"] = off.index.str.rsplit("-", n=1).str[1].astype(int); off["len"] = np.where(off.index.str.contains("-15m-"), 900, 300)
off = off[off.index.str.contains("-5m-|-15m-")]
Z = np.load("px.npz"); s0 = int(Z["s0"]); x = Z["tape"]; a = int(Z["a"]) // 1000; g = Z["g1"]; n = len(x); lx = np.log(x)
cs = np.concatenate([[0], np.nancumsum(x)])
def rv(k, w):
    d = np.full(n, np.nan); d[k:] = (lx[k:] - lx[:-k]) ** 2 / k
    return pd.Series(d).rolling(w, min_periods=int(w * .3)).mean().ffill(limit=30).values
v3 = np.exp(-3.22 + .24 * np.log(rv(1, 60)) + .30 * np.log(rv(10, 300)) + .26 * np.log(rv(10, 5400)))
v1 = np.maximum(.5 * rv(1, 60) + .5 * rv(1, 300), 2.25e-10)
rows = []
for r in off.itertuples():
    E = r.start + r.len; t = np.arange(E - 290, E - 5); i = t - a
    if i[0] < 0 or i[-1] >= len(g): continue
    lead, cl, clts = g[i, 4], g[i, 0], np.floor(g[i, 1] / 1000).astype(int) - s0
    e = E - s0; st = e - 62; done = np.clip(np.minimum(np.minimum(clts + 1, t - s0), e - 2) - st, 0, 60)
    A = np.where(done > 0, (cs[np.clip(st + done, 0, n)] - cs[max(st, 0)]) / np.maximum(done, 1), 0)
    m2 = (done * A + (60 - done) * lead) / 60; m1 = (done * A + (60 - done) * cl) / 60
    rr = E - t - 2.0; rest = 60 - done; w = np.where(rr > 60, rr - 40, rest ** 3 / 10800)
    j = np.clip(t - s0 - 2, 0, n - 1)
    rows.append(pd.DataFrame({"start": r.start, "len": r.len, "left": E - t, "zv": (m2 - r.k) / np.sqrt(v3[j] * m2 ** 2 * w + .25), "z1": (m1 - r.k) / np.sqrt(v1[j] * m1 ** 2 * w + 1.0),
                              "agree": (lead > r.k) == (m2 > r.k), "up": r.final >= r.k, "d": m2 - r.k, "fin": r.final - r.k}))
R = pd.concat(rows, ignore_index=True); R["per"] = np.where(R.start < 1797524000, "P0", np.where(R.start < 1797670800, "P1", "P2")); R.to_pickle("R.pkl")
print("windows", R.groupby(["len", "per"]).start.nunique().unstack().to_string())
def f(zc, zm, lo, hi, ln, zmax=99):
    X = R[(R.len == ln) & R.left.between(lo, hi) & (R[zc].abs() >= zm) & (R[zc].abs() < zmax) & R.agree].drop_duplicates("start")
    lost = (X[zc] > 0) != X.up
    return " ".join(f"{p}: {int(lost[X.per == p].sum())}/{(X.per == p).sum()}" for p in ("P0", "P1", "P2")) + f" | all {int(lost.sum())}/{len(X)} = {100 * lost.mean():.2f}%"
for ln in (300, 900):
    print("=== window length", ln)
    for zc, zs in (("z1", (2.5, 3, 3.5, 4)), ("zv", (1.5, 1.75, 2, 2.25, 2.5, 3))):
        for zm in zs: print(f"  {zc} >= {zm}: 20-120 s {f(zc, zm, 20, 120, ln)}   || 10-60 s {f(zc, zm, 10, 60, ln)}   || 120-280 s {f(zc, zm, 120, 280, ln)}")

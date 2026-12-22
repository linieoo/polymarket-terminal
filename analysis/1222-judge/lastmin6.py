"""Who knows more late in a 5m window: the market's middle or our chance? Logistic weights by second, before (his 1 s books) and since the switch (ours + his 100 ms)."""
import numpy as np, pandas as pd, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import lastmin5 as L5
from lastmin4 import zed, Z, t5, ms100, n, S0
Y = L5.Y; lg = lambda p: np.log(p / (1 - p)); clip = lambda p: np.clip(p, .003, .997)
def fit(x, y, it=30):
    b = np.zeros(x.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-x @ b)); H = (x * (p * (1 - p))[:, None]).T @ x + 1e-6 * np.eye(len(b)); b += np.linalg.solve(H, x.T @ (y - p))
    return b, np.sqrt(np.diag(np.linalg.inv(H)))
def ll(p, y): return -np.mean(np.where(y > .5, np.log(p), np.log(1 - p)))
def show(nm, pm, q, y):
    ok = np.isfinite(pm) & np.isfinite(q); pm, q, y = clip(pm[ok]), clip(q[ok]), y[ok]; b, se = fit(np.c_[lg(pm), lg(q)], y); print(f"{nm:34s} {len(y):5d} windows | log loss ours {ll(pm,y):.4f} market {ll(q,y):.4f} | weight ours {b[0]:+.2f} (±{se[0]:.2f}) market {b[1]:+.2f} (±{se[1]:.2f})")
G = pd.read_pickle("Gz.pkl"); G["pu"] = np.where(G.lead > 0, G.pl, 1 - G.pl); G["mu"] = np.where(G.lead > 0, G.ask, 1 - G.ask)  # ask side only: the middle is not in this set
mine = set(Y.start.unique())
for sec in (60, 120, 180, 210, 240, 250, 260, 270, 280):
    a = Y[(Y.sec >= sec - .5) & (Y.sec < sec + 2)].groupby("start").head(1); a = a[(a.a1p - a.b1p) <= .05]; q = ((a.a1p + a.b1p) / 2).values; pm = t5(a.z.values); y = a.w.astype(float).values; R = []
    for s, z in Z.items():
        if s in mine: continue
        t, L, age, A, up = ms100.W[s]; i = np.searchsorted(t, sec * 1000)
        if i < len(t) and A[i, 10] - A[i, 0] <= 5: R.append((t5(z[i]), (A[i, 0] + A[i, 10]) / 200, up))
    R = np.array(R, float).reshape(-1, 3); show(f"since the switch, {sec} s", np.r_[pm, R[:, 0]], np.r_[q, R[:, 1]], np.r_[y, R[:, 2]])
    g = G[G.sec == sec]
    if len(g) > 100: show(f"  21 Nov-12 Dec, {sec} s (ask)", g.pu.values, g.mu.values, np.where(g.lead > 0, g.win, 1 - g.win))

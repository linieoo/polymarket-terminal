"""Last-minute value: chance that the leader wins from what is already in the final average, today's volatility and fat tails; buy when that beats ask + fee by `m`. Same three data sets as f4e."""
import numpy as np, pandas as pd, io, contextlib, sys
with contextlib.redirect_stdout(io.StringIO()):
    import ms100, f4e, f4e3
from f4e import F
S0, now, cl, bn = f4e3.S0, f4e3.now, f4e3.cl, f4e3.Z["bn"]; n = len(cl); lx = np.log(pd.Series(bn).ffill().values); clf = np.where(np.isnan(cl), now, cl); C = np.r_[0, np.nancumsum(clf)]
def rv(k, w):
    d = np.full(n, np.nan); d[k:] = (lx[k:] - lx[:-k]) ** 2 / k; return pd.Series(d).rolling(w, min_periods=int(w * .3)).mean().ffill(limit=30).values
V = np.exp(-3.22 + .24 * np.log(rv(1, 60) + 1e-13) + .30 * np.log(rv(10, 300) + 1e-13) + .26 * np.log(rv(10, 5400) + 1e-13))
def t5(z):
    t = z * np.sqrt(5 / 3); th = np.arctan(t / np.sqrt(5)); return .5 + (th + np.sin(th) * np.cos(th) * (1 + 2 / 3 * np.cos(th) ** 2)) / np.pi
def zed(start, sec, K, price=now):
    """z of Up at second `sec` of the window: everything known at the end of second sec-1 (exchange price) and sec-2 (Chainlink)"""
    start, sec = np.asarray(start), np.asarray(sec); i = start + sec - 1 - S0; ok = (i > 5400) & (i < n); i = np.where(ok, i, 5401); a = start + 240 - S0; a = np.where(ok, a, 0)
    seen = np.clip(sec - 241, 0, 60); s = price[i]; done = np.where(seen > 0, C[np.clip(a + seen, 0, n)] - C[np.clip(a, 0, n)], 0.); rest = 60 - seen; m = (done + rest * s) / 60; r = 301 - sec
    w = np.where(r > 60, r - 40, rest ** 3 / 10800.); sd = np.sqrt(V[i] * s ** 2 * w + .25); return np.where(ok, (m - K) / sd, np.nan)
if __name__ == "__main__":
    G = pd.read_pickle("G3.pkl"); G = G[(G.start >= 1795219200) & (G.sec >= 180)].copy(); st = G.start.unique(); G["K"] = G.start.map(pd.Series([f4e3.strike(s) for s in st], st)); G["z"] = zed(G.start.values, G.sec.values, G.K.values)
    X = F[F.sec >= 180].copy(); X["isec"] = X.sec.round().astype(int); X["K"] = X.k; X["z"] = zed(X.start.values, X.isec.values, X.K.values); print("our windows with a tape", X[X.z.notna()].start.nunique(), "of", X.start.nunique())
    for A in (G, X): A["pl"] = t5(np.abs(A.z)); A["side"] = np.sign(A.z) == np.sign(A.lead); A.loc[~A.side, "pl"] = 1 - A.pl
    G.to_pickle("Gz.pkl"); X.to_pickle("Xz.pkl")
    for nm, A in (("21 Nov-12 Dec", G), ("ours 17-20 Dec", X)):
        B = A[(A.ask > .5) & (A.ask < .99) & A.pl.notna()]; B = B.assign(val=B.pl - B.ask - .05 * B.ask * (1 - B.ask), sb=pd.cut(B.sec, [180, 210, 240, 255, 270, 285, 300]), vb=pd.cut(B.pl - B.ask, [-1, -.1, -.05, -.02, 0, .02, .05, .1, .2, 1]))
        print("==", nm, "calibration: mean result less ask, cents, by our chance less ask (rows) and second (columns); then the number of windows")
        B["r"] = 100 * (B.win - B.ask); t = B.groupby(["vb", "sb", "start"], observed=True).r.mean().groupby(level=[0, 1], observed=True).agg(["mean", "size"]); print(t["mean"].unstack().round(1).to_string()); print(t["size"].unstack().to_string())

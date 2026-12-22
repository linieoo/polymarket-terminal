"""As lastmin2, but with the exchange price of the very moment (ticks for the 100 ms books, the bots' own `spot_lead` for our books), not the last full second's."""
import numpy as np, pandas as pd, io, contextlib, pickle, os
with contextlib.redirect_stdout(io.StringIO()):
    import ms100, f4e3
    from f4e import stats, F
from lastmin import V, C, S0, n, t5
gap = pd.Series(f4e3.Z["gap"]).ffill().values; fee = lambda p: .05 * p * (1 - p)
def zed(ts, start, K, s):
    """ts: seconds (float), s: price of the moment on Chainlink's scale; Chainlink's own seconds are known up to 1.2 s ago"""
    i = np.clip(np.floor(ts).astype(int) - 1 - S0, 5401, n - 1); a = start + 240 - S0; seen = np.clip(np.floor(ts - 1.2).astype(int) + 1 - (start + 240), 0, 60); done = np.where(seen > 0, C[np.clip(a + seen, 0, n)] - C[np.clip(a, 0, n)], 0.)
    rest = 60 - seen; m = (done + rest * s) / 60; r = start + 300 - ts; w = np.where(r > 60, r - 40, rest ** 3 / 10800.); return (m - K) / np.sqrt(V[i] * s ** 2 * w + .25)
res = pd.concat([pd.read_csv(f) for f in sorted(ms100.glob.glob(ms100.D + "*results*"))]).set_index("start"); bi = pd.concat([pd.read_csv(f) for f in sorted(ms100.glob.glob(ms100.D + "*binance*"))]).sort_values("received_ms"); T, P = bi.received_ms.values, bi.price.values
Z = {}
for s, (t, L, age, A, up) in ms100.W.items():
    if s + 300 > S0 + n: continue
    q = np.searchsorted(T, s * 1000 + t, side="right") - 1; ts = s + t / 1000; Z[s] = zed(ts, s, res.price_to_beat[s], P[q] + gap[np.clip(np.floor(ts).astype(int) - 1 - S0, 0, n - 1)])
def run(m, lo, hi, a, b, lat=200, usd=20., tries=3, keep=0., top=None, W=None):
    R = []
    for s, z in Z.items():
        if W is not None and s not in W: continue
        t, L, age, A, up = ms100.W[s]; ask1, ask0 = A[:, 10] / 100, 1 - A[:, 0] / 100; p1 = t5(z); side = p1 >= .5; ask = np.where(side, ask1, ask0); pr = np.where(side, p1, 1 - p1); v = pr - ask - fee(ask); k = 0; nxt = 0
        ok = (t >= lo * 1000) & (t <= hi * 1000) & (v >= m) & (ask >= a) & (ask <= b) & (age <= 2000) & (v < top if top else True)
        for i in np.nonzero(ok)[0]:
            if t[i] < nxt: continue
            k += 1; nxt = t[i] + 3000; j = min(np.searchsorted(t, t[i] + lat), len(t) - 1); lim = min(b, np.floor(100 * (pr[i] - keep * m - fee(ask[i]))) / 100); g, c = ms100.buy(A[j], int(side[i]), usd, 100 * lim)
            if g >= 5:
                p = c / g; m5 = np.searchsorted(t, t[j] + 5000); mid = np.nan
                if m5 < len(t): mm = (A[m5, 0] + A[m5, 10]) / 200; mid = 100 * ((mm if side[i] else 1 - mm) - p)
                R.append((s, t[i] / 1000, p, g, float(side[i] == up) * g - c - fee(p) * g, c, float(side[i] == up), mid, pr[i])); break
            if k >= tries: break
    return pd.DataFrame(R, columns=["start", "sec", "p", "sh", "pl", "cost", "win", "m5", "chance"])
X = F[(F.sec >= 175)].copy(); X = X[(X.start + 300 < S0 + n) & (X.start > S0 + 5400)]; X["s"] = X.spot_lead.where(X.spot_lead.notna(), X.spot); X["z"] = zed(X.ts.values / 1000, X.start.values, X.k.values, X.s.values); up = X.z > 0
X["ask"] = np.where(up, X.a1p, 1 - X.b1p); X["bid"] = np.where(up, X.b1p, 1 - X.a1p); X["win"] = (X.w.astype(bool) == up).astype(float); X["pl"] = t5(np.abs(X.z)); X["val"] = X.pl - X.ask - fee(X.ask); g = X.groupby("start"); nu = g.z.shift(-1) > 0
X["nask"] = np.where(nu == up, g.ask.shift(-1), 1 - g.bid.shift(-1)); X["nval"] = X.pl - X.nask - fee(X.nask)
def rule(m, lo, hi, a, b, keep=0., top=None):
    x = X[(X.sec >= lo) & (X.sec <= hi) & (X.val >= m) & (X.ask >= a) & (X.ask <= b) & ((X.val < top) if top else True)].groupby("start").head(1); return x, x[(x.nval >= keep * m) & (x.nask <= b + .02)]
if __name__ == "__main__":
    print(len(Z), "windows of his,", X.start.nunique(), "of ours")
    for lo, hi in ((240, 285), (180, 239)):
        for a, b in ((.5, .97),):
            for m in (.02, .05, .08, .12):
                x, y = rule(m, lo, hi, a, b); print(f"{lo}-{hi}s ask {a:.2f}-{b:.2f} value>={100*m:.0f}c\n   ours 17-20 Dec same {stats(x,'ask',.05)} | next {stats(y,'nask',.05)}\n   100 ms, 200 ms later: {ms100.line(run(m, lo, hi, a, b))}", flush=True)
    for lat in (0, 100, 200, 500, 1000): print("value>=5c 180-285, order", lat, "ms later:", ms100.line(run(.05, 180, 285, .5, .97, lat=lat)))

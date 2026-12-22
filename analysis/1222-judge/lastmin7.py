"""Our chance and the market's middle put together (weights learned on 21 Nov-12 Dec only), bought when that beats ask + fee by m: tested since the switch."""
import numpy as np, pandas as pd, io, contextlib, sys
with contextlib.redirect_stdout(io.StringIO()):
    import lastmin5 as L5
from lastmin4 import zed, Z, t5, ms100, n, S0, fee
from lastmin6 import fit, lg, clip
from f4e import stats
Y = L5.Y.copy(); G = pd.read_pickle("Gz.pkl"); G["mid"] = (G.a0 + 1 - G.a1) / 2; G = G[(G.a0 + G.a1 - 1) <= .06]; G["pu"] = np.where(G.lead > 0, G.pl, 1 - G.pl); G["y"] = np.where(G.lead > 0, G.win, 1 - G.win); G = G.dropna(subset=["pu", "mid"])
SL = [(180, 210), (210, 240), (240, 250), (250, 260), (260, 270), (270, 286)]; B = {}
for lo, hi in SL:
    g = G[(G.sec >= lo) & (G.sec < hi)]; b, se = fit(np.c_[lg(clip(g.pu.values)), lg(clip(g.mid.values))], g.y.values); B[lo, hi] = b
    if __name__ == "__main__": print(f"{lo}-{hi}s: weight ours {b[0]:.2f}, market {b[1]:.2f} ({g.start.nunique()} windows)")
def both(sec, pu, mid):
    a = np.full(len(pu), np.nan)
    for (lo, hi), b in B.items():
        k = (sec >= lo) & (sec < hi); a[k] = 1 / (1 + np.exp(-(b[0] * lg(clip(pu[k])) + b[1] * lg(clip(mid[k])))))
    return a
def prep(sec, pu, bid, ask, wide=.06):  # Up's bid and ask -> best side's chance, ask, value
    mid = np.where(ask - bid <= wide, (bid + ask) / 2, np.nan); p = both(sec, pu, mid); vu = p - ask - fee(ask); dn = 1 - bid; vd = 1 - p - dn - fee(dn); up = vu >= vd; return np.where(up, p, 1 - p), np.where(up, ask, dn), np.where(up, vu, vd), up
Y = Y[Y.sec >= 180].copy(); pr, ask, val, up = prep(Y.sec.values, t5(Y.z.values), Y.b1p.values, Y.a1p.values); Y["p2"], Y["ask"], Y["val"], Y["up"] = pr, ask, val, up; Y["win"] = (Y.w.astype(bool) == Y.up).astype(float); g = Y.groupby("start"); na, nb = g.a1p.shift(-1), g.b1p.shift(-1); Y["nask"] = np.where(Y.up, na, 1 - nb); Y["nval"] = Y.p2 - Y.nask - fee(Y.nask)
def ours(m, lo, hi, a, b):
    x = Y[(Y.sec >= lo) & (Y.sec <= hi) & (Y.val >= m) & (Y.ask >= a) & (Y.ask <= b)].groupby("start").head(1); return x, x[(x.nval >= 0) & (x.nask <= b + .02)]
Q = {}
for s, z in Z.items():
    t, L, age, A, up_ = ms100.W[s]; Q[s] = prep(t / 1000, t5(z), A[:, 0] / 100, A[:, 10] / 100)
def his(m, lo, hi, a, b, lat=200, usd=20., only=None, tries=3):
    R = []
    for s, (pr, ask, val, side) in Q.items():
        if only is not None and s not in only: continue
        t, L, age, A, up_ = ms100.W[s]; k = 0; nxt = 0
        for i in np.nonzero((t >= lo * 1000) & (t <= hi * 1000) & (val >= m) & (ask >= a) & (ask <= b) & (age <= 2000))[0]:
            if t[i] < nxt: continue
            k += 1; nxt = t[i] + 3000; j = min(np.searchsorted(t, t[i] + lat), len(t) - 1); lim = min(b, np.floor(100 * (pr[i] - fee(ask[i]))) / 100); gt, c = ms100.buy(A[j], int(side[i]), usd, 100 * lim)
            if gt >= 5:
                p = c / gt; m5 = np.searchsorted(t, t[j] + 5000); mid = np.nan
                if m5 < len(t): mm = (A[m5, 0] + A[m5, 10]) / 200; mid = 100 * ((mm if side[i] else 1 - mm) - p)
                R.append((s, t[i] / 1000, p, gt, float(side[i] == up_) * gt - c - fee(p) * gt, c, float(side[i] == up_), mid)); break
            if k >= tries: break
    return pd.DataFrame(R, columns=["start", "sec", "p", "sh", "pl", "cost", "win", "m5"])
def pool(y, r):
    a = (y.win - y.nask - fee(y.nask)).dropna(); b = r.pl / r.sh; c = np.r_[a, b]; return f"{len(c):4d} buys {100*c.mean():+6.2f}c (t {c.mean()/c.std()*len(c)**.5:+.1f})" if len(c) > 5 else "-"
if __name__ == "__main__":
    only = set(Z) - set(Y.start.unique())
    for lo, hi in ((240, 285), (180, 240), (180, 285)):
        for a, b in ((.3, .97), (.6, .97)):
            for m in (.01, .02, .04, .06, .08):
                x, y = ours(m, lo, hi, a, b); r = his(m, lo, hi, a, b); q = r[r.start.isin(only)] if len(r) else r
                print(f"{lo}-{hi}s ask {a:.2f}-{b:.2f} value {100*m:.0f}c+ | ours same {stats(x,'ask',.05)} | next {stats(y,'nask',.05)} | his {ms100.line(r)} | pooled {pool(y,q)}", flush=True)

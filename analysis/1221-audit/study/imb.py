"""Order-book imbalance as a trading signal, on the full tapes with an exact delay.
Signal: log((shares on the 5 best bid levels + 20) / (shares on the 5 best ask levels + 20)) of the book as received."""
import numba as nb, numpy as np, pandas as pd
import tapes, fair01
from mkr import loadw, order_ok, per
@nb.njit(cache=True)
def _i5(VB, VA, bb, ba, lv):
    s = 0.0; k = 0; q = bb
    while q > 0 and k < lv and q > bb - 130:
        if VB[q] > 0: s += VB[q]; k += 1
        q -= 1
    a = 0.0; k = 0; q = ba
    while q < 1000 and k < lv and q < ba + 130:
        if VA[q] > 0: a += VA[q]; k += 1
        q += 1
    return np.log((s / 100 + 20) / (a / 100 + 20))
@nb.njit(cache=True)
def signals(recv, kd, px, sz, t0, t1, th, cool, lv, maxsp):
    """every moment |i5| first reaches th (then a pause of cool ms): time, side, seen bid, ask, i5"""
    out = np.zeros((4000, 6)); nf = 0; VB = np.zeros(1001, np.int64); VA = np.zeros(1001, np.int64); bb = 0; ba = 1000; last = -10**15; n = len(recv); prev = 0.0
    for j in range(n):
        k = kd[j]; q = px[j]
        if k == 4: VB[:] = 0; VA[:] = 0; bb = 0; ba = 1000
        elif k == 0:
            VB[q] = sz[j]
            if sz[j] > 0 and q > bb: bb = q
            elif sz[j] == 0 and q == bb:
                while bb > 0 and VB[bb] == 0: bb -= 1
        elif k == 1:
            VA[q] = sz[j]
            if sz[j] > 0 and q < ba: ba = q
            elif sz[j] == 0 and q == ba:
                while ba < 1000 and VA[ba] == 0: ba += 1
        else: continue
        if j + 1 < n and recv[j + 1] == recv[j]: continue   # end of this message
        t = recv[j]
        if t < t0 or t > t1 or t - last < cool or bb <= 0 or ba >= 1000 or ba <= bb or ba - bb > maxsp: continue
        i5 = _i5(VB, VA, bb, ba, lv)
        if abs(i5) >= th and nf < 4000:
            out[nf, 0] = t; out[nf, 1] = 1 if i5 > 0 else -1; out[nf, 2] = bb; out[nf, 3] = ba; out[nf, 4] = i5; out[nf, 5] = t - last; nf += 1; last = t
    return out[:nf]
@nb.njit(cache=True)
def quotes(ts, kd, px, sz, tq, usd, lim, side):
    """state of the exchange's book at each tq (sorted): bid, ask, avg price and shares filled for a buy of `usd` with limit lim on `side`"""
    n = len(ts); B = np.zeros(1001, np.int64); A = np.zeros(1001, np.int64); bb = 0; ba = 1000; i = 0; out = np.zeros((len(tq), 4))
    for g in range(len(tq)):
        while i < n and ts[i] <= tq[g]:
            k = kd[i]; q = px[i]
            if k == 4: B[:] = 0; A[:] = 0; bb = 0; ba = 1000
            elif k == 0:
                B[q] = sz[i]
                if sz[i] > 0 and q > bb: bb = q
                elif sz[i] == 0 and q == bb:
                    while bb > 0 and B[bb] == 0: bb -= 1
            elif k == 1:
                A[q] = sz[i]
                if sz[i] > 0 and q < ba: ba = q
                elif sz[i] == 0 and q == ba:
                    while ba < 1000 and A[ba] == 0: ba += 1
            i += 1
        out[g, 0] = bb; out[g, 1] = ba
        if usd > 0:
            left = usd; sh = 0.0; r = ba if side[g] > 0 else 1000 - bb
            while r < 1000 and r <= lim[g] and left > 1e-9:
                z = A[r] if side[g] > 0 else B[1000 - r]
                if z > 0: x = min(left, z / 100.0 * r / 1000.0); sh += x / (r / 1000.0); left -= x
                r += 1
            out[g, 2] = (usd - left) / sh if sh > 0 else 0; out[g, 3] = sh
    return out
def sig(W, th=1.5, cool=1000, lv=5, a=10, b=295, maxsp=30):
    rows = []
    for s, (recv, ts, kd, px, sz) in W.items():
        if recv[0] > (s + 5) * 1000: continue
        x = signals(recv.astype(np.int64), kd.astype(np.int64), px.astype(np.int64), sz.astype(np.int64), (s + 300 - b) * 1000, (s + 300 - a) * 1000, th, cool, lv, maxsp)
        if len(x): rows.append(np.column_stack([np.full(len(x), s), x]))
    X = pd.DataFrame(np.concatenate(rows), columns=["start", "t", "side", "bid", "ask", "i5", "gap"]); X["up"] = (fair01.O5.final.reindex(X.start).values >= fair01.O5.k.reindex(X.start).values).astype(int)
    X["won"] = np.where(X.side > 0, X.up, 1 - X.up); X["per"] = [per(s) for s in X.start]; X["a0"] = np.where(X.side > 0, X.ask, 1000 - X.bid) / 1000; X["m0"] = np.where(X.side > 0, X.bid + X.ask, 2000 - X.bid - X.ask) / 2000
    X["left"] = X.start + 300 - X.t / 1000
    return X
def fills(W, X, ds=(0, 45, 75, 110, 145, 200, 300, 1000), usd=50., slip=0.0, marks=(2000, 5000, 15000, 30000)):
    X = X.sort_values(["start", "t"]).reset_index(drop=True)
    for s, g in X.groupby("start"):
        recv, ts, kd, px, sz = W[s]; ts = order_ok(ts).astype(np.int64); K = (kd.astype(np.int64), px.astype(np.int64), sz.astype(np.int64)); sd = g.side.values.astype(np.int64); lim = np.round((g.a0.values + slip) * 1000 + 1e-6).astype(np.int64)
        for d in ds:
            q = quotes(ts, *K, (g.t.values + d).astype(np.int64), usd, lim, sd)
            X.loc[g.index, f"p{d}"] = np.where(q[:, 3] > 0, q[:, 2], np.nan); X.loc[g.index, f"s{d}"] = q[:, 3]; X.loc[g.index, f"b{d}"] = np.where(sd > 0, q[:, 1], 1000 - q[:, 0]) / 1000
        for m in marks:
            q = quotes(ts, *K, (g.t.values + m).astype(np.int64), 0., lim, sd); mm = (q[:, 0] + q[:, 1]) / 2000; ok = (q[:, 0] > 0) & (q[:, 1] < 1000)
            X.loc[g.index, f"m{m}"] = np.where(ok, np.where(sd > 0, mm, 1 - mm), np.nan)
    return X
def rep(X, nm, d):
    f = X[X[f"p{d}"].notna()]; p = f[f"p{d}"]; fee = .05 * p * (1 - p); r = f.won - p - fee; c = (f.a0 > 0)
    g = pd.DataFrame({"start": f.start, "pnl": r * f[f"s{d}"], "cost": p * f[f"s{d}"]}).groupby("start").sum(); t = g.pnl.mean() / g.pnl.std() * np.sqrt(len(g)) if len(g) > 2 else 0
    s = f"{nm:26s} d{d:4d}: n {len(X):5d} filled {len(f)/max(1,len(X)):.2f} win {f.start.nunique():3d} px {p.mean():.3f} | c/share net: " + " ".join(f"{int(m[1:])//1000}s {100*(f[m]-p-fee).mean():+.2f}" for m in X.columns if m[0] == "m" and m != "m0") + f" outcome {100*r.mean():+.2f} | roi {100*g.pnl.sum()/max(1,g.cost.sum()):+.2f}% t {t:+.1f}"
    for pr in ("P0", "P1", "P2"):
        k = f.per == pr
        if k.any(): s += f" {pr} {100*(f.m15000-p-fee)[k].mean():+.2f}/{100*r[k].mean():+.2f}"
    print(s, flush=True)
if __name__ == "__main__":
    import time; t0 = time.time(); W = loadw(); print(len(W), "windows", round(time.time() - t0, 1), "s")
    for th in (1.5, 2.0, 2.5, 3.0):
        X = fills(W, sig(W, th)); X = X[(X.m0 > .05) & (X.m0 < .95)]
        for d in (0, 45, 75, 110, 145, 200, 300, 1000): rep(X, f"|i5|>={th}", d)
        print(round(time.time() - t0, 1), "s")

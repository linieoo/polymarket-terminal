"""Taker on the corrected model's edge with an exact delay: decide on the book we have seen, trade on the exchange's book d ms later."""
import numba as nb, numpy as np, pandas as pd
import fair01
from mkr import loadw, order_ok, per
@nb.njit(cache=True)
def taker(recv, ts, kd, px, sz, tg, p, d, emin, margin, usd, maxb, cool, lo, hi, use_mid, w):
    """out: decision ms, side (0 Up, 1 Down), seen ask, limit, filled price, shares, model p of the side, best ask at arrival, mid 5 s later index"""
    out = np.zeros((64, 9)); nf = 0; n = len(recv)
    B = np.zeros(1001, np.int64); A = np.zeros(1001, np.int64); VB = np.zeros(1001, np.int64); VA = np.zeros(1001, np.int64)
    i = 0; j = 0; bb = 0; ba = 1000; last = -10**15; buys = 0
    for g in range(len(tg)):
        t = tg[g]
        while j < n and recv[j] <= t:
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
            j += 1
        if np.isnan(p[g]) or bb == 0 or ba == 1000 or t - last < cool or buys >= maxb or ba - bb > 60: continue
        m = (bb + ba) / 2000.0; f = p[g]
        if use_mid > 0:
            lf = (1 - use_mid) * np.log(f / (1 - f)) + use_mid * np.log(m / (1 - m)); f = 1 / (1 + np.exp(-lf))
        for s in range(2):
            a = ba / 1000.0 if s == 0 else 1 - bb / 1000.0; q = f if s == 0 else 1 - f
            if a < lo or a > hi: continue
            if q - a - .05 * a * (1 - a) < emin: continue
            # limit: the dearest price that still leaves margin
            L = a
            while L + .01 <= .99 and q - (L + .01) - .05 * (L + .01) * (1 - L - .01) >= margin: L += .01
            te = t + d; last = t; buys += 1
            while i < n and ts[i] <= te:
                k = kd[i]
                if k == 4: B[:] = 0; A[:] = 0
                elif k == 0: B[px[i]] = sz[i]
                elif k == 1: A[px[i]] = sz[i]
                i += 1
            left = usd; sh = 0.0; best = 0.0
            for r in range(1, 1000):
                c = r if s == 0 else 1000 - r
                z = A[c] if s == 0 else B[c]
                if z <= 0: continue
                pr = r / 1000.0
                if best == 0: best = pr
                if pr > L + 1e-9: break
                x = min(left, z / 100.0 * pr); sh += x / pr; left -= x
                if left <= 1e-9: break
            if nf < 64:
                out[nf, 0] = t; out[nf, 1] = s; out[nf, 2] = a; out[nf, 3] = L; out[nf, 4] = (usd - left) / sh if sh > 0 else 0; out[nf, 5] = sh; out[nf, 6] = q; out[nf, 7] = best; out[nf, 8] = g; nf += 1
            break
    return out[:nf]
def prep(W):
    P = {}
    for s in W:
        o = fair01.fair(s, s + 3, s + 295)
        if o is not None: P[s] = o
    return P
def run(W, P, d=145, emin=.05, margin=.02, usd=50., maxb=3, cool=5000, lo=.05, hi=.95, use_mid=0., a=10, b=295):
    rows = []
    for s, (recv, ts, kd, px, sz) in W.items():
        if s not in P or recv[0] > (s + 5) * 1000: continue
        tg, p, z, sd, lead = P[s]; left = s + 300 - tg / 1000; k = (left >= a) & (left <= b)
        r = taker(recv.astype(np.int64), order_ok(ts).astype(np.int64), kd.astype(np.int64), px.astype(np.int64), sz.astype(np.int64), tg[k], np.clip(p[k], 1e-4, 1 - 1e-4), d, emin, margin, usd, maxb, cool, lo, hi, use_mid, 0)
        if len(r): rows.append(np.column_stack([np.full(len(r), s), r, np.full(len(r), float(fair01.O5.final[s] >= fair01.O5.k[s]))]))
    X = pd.DataFrame(np.concatenate(rows) if rows else np.zeros((0, 11)), columns=["start", "ts", "side", "ask", "lim", "px", "sh", "q", "arr", "g", "up"])
    X["won"] = np.where(X.side == 0, X.up, 1 - X.up); X["cost"] = X.px * X.sh; X["pnl"] = (X.won - X.px - .05 * X.px * (1 - X.px)) * X.sh; X["left"] = X.start + 300 - X.ts / 1000; X["per"] = [per(s) for s in X.start]
    return X
def summ(X, name, W=None):
    f = X[X.sh > 0]; w = f.groupby("start").pnl.sum()
    s = f"{name:40s} tries {len(X):5d} filled {len(f)/max(1,len(X)):.2f} cost {f.cost.sum():8.0f} pnl {f.pnl.sum():+7.0f} ({100*f.pnl.sum()/max(1,f.cost.sum()):+.1f}%) t {w.mean()/w.std()*np.sqrt(len(w)) if len(w)>2 else 0:+.1f}"
    for p in ("P0", "P1", "P2"):
        q = f[f.per == p]
        if len(q): s += f" | {p} {q.pnl.sum():+6.0f} ({100*q.pnl.sum()/q.cost.sum():+.1f}%)"
    print(s, flush=True)

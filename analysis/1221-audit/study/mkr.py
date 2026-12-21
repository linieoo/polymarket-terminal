"""Maker strategies on the order-book tapes: (a) quoting around the corrected model or the book+model, (b) resting bids on the locked winner."""
import sys, glob, time
import numpy as np, pandas as pd
import tapes, fair01, esim, esim2
O5 = fair01.O5
def loadw(pattern="tape-*.zst"):
    W = tapes.windows("5m", pattern); out = {}
    for slug, a in W.items():
        s = int(slug.rsplit("-", 1)[1])
        if s in O5.index: out[s] = a
    return out
def order_ok(ts):  # exchange time must not run backwards for the simulator's exchange clock
    return np.maximum.accumulate(ts)
def per(s): return "P0" if s < 1797524000 else "P1" if s < 1797670800 else "P2"
def run(W, fairfn, lat_new=45, lat_can=45, h=.01, h_cancel=.005, nlev=1, step=1, size=50., max_inv=200., skew=0., qm=0, lo=30, hi=970, one=0, maxf=20000, xd=None, capfn=None):
    rows = []; wins = []
    for s, (recv, ts, kd, px, sz) in W.items():
        F = fairfn(s)
        if F is None: continue
        tg, f = F
        cov = recv[0] <= (s + 5) * 1000 and recv[-1] >= (s + 290) * 1000
        if not cov: continue
        ar = (recv.astype(np.int64), order_ok(ts).astype(np.int64), kd.astype(np.int64), px.astype(np.int64), sz.astype(np.int64), tg, f, 0, len(tg), lat_new, lat_can, h, h_cancel, nlev, step, size * 100, max_inv * 100, skew / 100, qm, lo, hi, maxf, one)
        if xd is None: out, inv, sent = esim.maker(*ar)
        else: out, inv, sent, rej = esim2.maker(*ar, xd if xd >= 0 else (150 if s < 1797606000 else 100), np.zeros(len(tg), np.int64) if capfn is None else capfn(s, tg, W[s]))
        up = float(O5.final[s] >= O5.k[s])
        sh = out[:, 3] / 100; p = out[:, 2] / 1000; pnl = np.where(out[:, 1] == 0, up - p, p - up) * sh
        wins.append((s, per(s), pnl.sum(), sh.sum(), len(out), sent))
        if len(out): rows.append(np.column_stack([np.full(len(out), s), out[:, 0], out[:, 1], p, sh, out[:, 4], out[:, 5], pnl, np.full(len(out), up)]))
    R = pd.DataFrame(np.concatenate(rows) if rows else np.zeros((0, 9)), columns=["start", "ts", "side", "p", "sh", "fair", "cause", "pnl", "up"])
    return R, pd.DataFrame(wins, columns=["start", "per", "pnl", "sh", "fills", "sent"])
def summ(R, V, name):
    t = V.pnl.mean() / V.pnl.std() * np.sqrt(len(V)) if len(V) > 2 and V.pnl.std() > 0 else 0
    s = f"{name:44s} win {len(V):3d} fills {len(R):6d} sh {V.sh.sum():9.0f} pnl {V.pnl.sum():+8.0f} c/sh {100*V.pnl.sum()/max(1,V.sh.sum()):+.2f} t {t:+.1f} |"
    for p in ("P0", "P1", "P2"):
        q = V[V.per == p]
        if len(q): s += f" {p}: {q.pnl.sum():+7.0f} ({100*q.pnl.sum()/max(1,q.sh.sum()):+.2f}c)"
    print(s, flush=True)
def f_model(s):
    o = fair01.fair(s, s + 5, s + 292); return None if o is None else (o[0], o[1])
def f_lock(z0, zc, a, b, keepto=3):
    def fn(s):
        o = fair01.fair(s, s + 5, s + 298)
        if o is None: return None
        tg, p, z, sd, lead = o; left = s + 300 - tg / 1000
        f = np.full(len(tg), np.nan); on = 0
        for i in range(len(tg)):
            if np.isnan(z[i]) or left[i] < keepto: on = 0
            elif on == 0:
                if a <= left[i] <= b and abs(z[i]) >= z0: on = 1 if z[i] > 0 else -1
            elif on * z[i] < zc: on = 0
            if on: f[i] = .9975 if on > 0 else .0025
        return tg, f
    return fn

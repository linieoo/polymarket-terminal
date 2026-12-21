"""Maker quoting around the book's own fair price: mid + kappa x imbalance (and optionally the corrected model)."""
import sys, time
import numba as nb, numpy as np, pandas as pd
import fair01, esim
from mkr import loadw, run, summ
from imb import _i5
@nb.njit(cache=True)
def seen(recv, kd, px, sz, tg, lv):
    out = np.full((len(tg), 4), np.nan); VB = np.zeros(1001, np.int64); VA = np.zeros(1001, np.int64); bb = 0; ba = 1000; j = 0; n = len(recv)
    for g in range(len(tg)):
        ch = False
        while j < n and recv[j] <= tg[g]:
            k = kd[j]; q = px[j]; ch = True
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
        if bb > 0 and ba < 1000 and ba > bb:
            if ch or g == 0 or np.isnan(out[g - 1, 0]): out[g, 0] = (bb + ba) / 2000; out[g, 1] = _i5(VB, VA, bb, ba, lv); out[g, 2] = (ba - bb) / 1000
            else: out[g, 0] = out[g - 1, 0]; out[g, 1] = out[g - 1, 1]; out[g, 2] = out[g - 1, 2]
            out[g, 3] = tg[g] - recv[j - 1]
    return out
CACHE = {}
def f_book(W, kappa=.016, a=10, b=295, dt=50, lv=5, wm=0., cap=4., gate=0., maxage=2000, mlo=.05, mhi=.95):
    """fair = mid + kappa * i5, model pull wm (0..1) in logit; quotes only where |i5| <= cap and book fresh"""
    def fn(s):
        if s not in W: return None
        key = (s, dt, lv)
        if key not in CACHE:
            recv, ts, kd, px, sz = W[s]; tg = np.arange((s + 5) * 1000, (s + 298) * 1000, dt, dtype=np.int64)
            q = seen(recv.astype(np.int64), kd.astype(np.int64), px.astype(np.int64), sz.astype(np.int64), tg, lv)
            o = fair01.fair(s, s + 5, s + 298); pm = np.repeat(o[1], 100 // dt)[:len(tg)] if o is not None else np.full(len(tg), np.nan)
            CACHE[key] = (tg, q, pm)
        tg, q, pm = CACHE[key]; m = q[:, 0]; f = m + kappa * np.clip(q[:, 1], -cap, cap); left = s + 300 - tg / 1000
        if wm > 0:
            lg = lambda p: np.log(np.clip(p, .002, .998) / (1 - np.clip(p, .002, .998))); l = lg(f) * (1 - wm) + lg(pm) * wm; f = 1 / (1 + np.exp(-l))
        f = np.where((left >= a) & (left <= b) & (q[:, 2] <= .031) & (q[:, 3] <= maxage) & (m > mlo) & (m < mhi), f, np.nan)
        return tg, f
    return fn
if __name__ == "__main__":
    t0 = time.time(); W = loadw(); print(len(W), "windows", round(time.time() - t0, 1), "s")
    for kappa in (0., .008, .016, .024):
        for h, hc in ((.010, .005), (.015, .008), (.020, .010), (.030, .015)):
            R, V = run(W, f_book(W, kappa), lat_new=45, lat_can=45, h=h, h_cancel=hc, nlev=1, size=50, max_inv=200)
            summ(R, V, f"kappa {kappa} h {h} cancel {hc} lat45")
    print(round(time.time() - t0, 1), "s")

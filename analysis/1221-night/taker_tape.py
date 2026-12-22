"""Model takers on the tapes: buy a side whenever its ask is X below the corrected model's value after the fee; exact delay, real depth"""
import sys, time; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import glob, os, pickle, numba as nb, numpy as np, pandas as pd, fair01, tapes
from mkr import order_ok, per
@nb.njit(cache=True)
def play(recv, ts, kd, px, sz, tg, p, left, d, X, Xl, lo, hi, a0, b0, usd, cool, maxage, maxn):
    """rows: [t, side, ask seen, paid, shares, p model, left, age, ask 2 s later mid, mid 5 s later, best ask after the delay]"""
    n = len(recv); out = np.zeros((maxn, 11)); c = 0
    B = np.zeros(1001, np.int64); A = np.zeros(1001, np.int64); VB = np.zeros(1001, np.int64); VA = np.zeros(1001, np.int64)
    i = 0; j = 0; bb = 0; ba = 1000; last = -10**15; M = np.full(len(tg), np.nan)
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
        if j == 0: continue
        if bb > 0 and ba < 1000: M[g] = (bb + ba) / 2000.0
        elif bb >= 900: M[g] = (bb + 1000) / 2000.0
        elif ba <= 100: M[g] = ba / 2000.0
        if np.isnan(p[g]) or left[g] < a0 or left[g] > b0 or t - last < cool or c >= maxn: continue
        age = t - ts[j - 1]
        if age > maxage: continue
        best = -1.0; s = -1; ask = 0.0; pm = 0.0
        for e in range(2):
            if e == 0:
                if ba >= 1000: continue
                a = ba / 1000.0; q = p[g]
            else:
                if bb <= 0: continue
                a = 1 - bb / 1000.0; q = 1 - p[g]
            ed = q - a - .05 * a * (1 - a)
            if ed >= X and a >= lo and a <= hi and ed > best: best = ed; s = e; ask = a; pm = q
        if s < 0: continue
        last = t; te = t + d
        while i < n and ts[i] <= te:
            k = kd[i]
            if k == 4: B[:] = 0; A[:] = 0
            elif k == 0: B[px[i]] = sz[i]
            elif k == 1: A[px[i]] = sz[i]
            i += 1
        m_ = usd; sh = 0.0; first = 0.0
        for r in range(1, 1000):
            pr = r / 1000.0
            if pm - pr - .05 * pr * (1 - pr) < Xl: break
            q = A[r] if s == 0 else B[1000 - r]
            if q <= 0: continue
            if first == 0: first = pr
            x = min(m_, q / 100.0 * pr); sh += x / pr; m_ -= x
            if m_ <= 1e-9: break
        out[c, 0] = t; out[c, 1] = s; out[c, 2] = ask; out[c, 3] = (usd - m_) / sh if sh > 0 else 0; out[c, 4] = sh; out[c, 5] = pm; out[c, 6] = left[g]; out[c, 7] = age; out[c, 10] = first; c += 1
    for r in range(c):
        for h, col in ((2000, 8), (5000, 9)):
            g = int((out[r, 0] + d + h - tg[0]) // 100)
            if 0 <= g < len(tg): out[r, col] = M[g] if out[r, 1] == 0 else 1 - M[g]
            else: out[r, col] = np.nan
    return out[:c]
def run(W, d=145, X=.05, Xl=.02, lo=.05, hi=.95, a0=5, b0=290, usd=50., cool=2000, maxage=300, fn=None):
    rows = []
    for s, (recv, ts, kd, px, sz) in W.items():
        o = fair01.fair(s, s + 2, s + 298) if fn is None else fn(s)
        if o is None: continue
        tg, p, z, sd, lead = o; r = play(recv.astype(np.int64), order_ok(ts).astype(np.int64), kd.astype(np.int64), px.astype(np.int64), sz.astype(np.int64), tg, p, s + 300 - tg / 1000, d, X, Xl, lo, hi, float(a0), float(b0), usd, cool, maxage, 400)
        if len(r): rows.append(np.column_stack([np.full(len(r), s), r, np.full(len(r), float(fair01.O5.final[s] >= fair01.O5.k[s]))]))
    D = pd.DataFrame(np.concatenate(rows) if rows else np.zeros((0, 13)), columns=["start", "ts", "side", "ask", "paid", "sh", "pm", "left", "age", "m2", "m5", "first", "up"])
    D["won"] = np.where(D.side == 0, D.up, 1 - D.up); return D
def summ(D, nm, nw):
    F = D[D.sh > 0]; fee = .05 * F.paid * (1 - F.paid)
    if len(F) == 0: print(nm, "no fills"); return
    pnl = (F.won - F.paid - fee) * F.sh; w = pnl.groupby(F.start).sum(); w = w.reindex(np.arange(nw)).fillna(0) if False else w; t = w.mean() / w.std() * len(w) ** .5 if len(w) > 2 else 0
    top = w.abs().sort_values(ascending=False).index[:3]; c = lambda v: 100 * np.nansum(v * F.sh) / np.nansum(F.sh * v.notna())
    s = f"{nm:34s} tries {len(D):5d} filled {100*len(F)/len(D):3.0f}% in {F.start.nunique():3d}w paid {F.paid.mean():.3f} model edge {c(F.pm-F.paid-fee):+.1f}c | 2 s {c(F.m2-F.paid-fee):+.2f}c 5 s {c(F.m5-F.paid-fee):+.2f}c final {c(F.won-F.paid-fee):+.2f}c | ${pnl.sum():+.0f} on ${(F.paid*F.sh).sum():.0f} = {100*pnl.sum()/(F.paid*F.sh).sum():+.1f}% t {t:+.1f}, without its 3 biggest windows ${w.drop(top).sum():+.0f}"
    print(s, flush=True)
def load(a, b):
    W = {}
    for p in sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst"))[a::b]:
        for slug, x in tapes.windows("5m", os.path.basename(p)).items():
            s = int(slug.rsplit("-", 1)[1])
            if s in fair01.O5.index and len(x[0]) and x[0][-1] >= (s + 290) * 1000 and x[0][0] <= (s + 5) * 1000: W[s] = x
    return W
if __name__ == "__main__":
    a, b = int(sys.argv[1]), int(sys.argv[2]); t0 = time.time(); W = load(a, b); out = {"n": list(W)}
    for X in (.02, .03, .05, .08, .12):
        for d in (0, 50, 105, 145, 300): out[f"edge>={X} delay {d}"] = run(W, d=d, X=X, Xl=max(.01, X * .5))
    for X in (.05, .08): out[f"edge>={X} delay 145 any age"] = run(W, X=X, Xl=X * .5, maxage=10**9)
    pickle.dump(out, open(f"/tmp/tt_{a}.pkl", "wb")); print(a, len(W), round(time.time() - t0, 1), "s")

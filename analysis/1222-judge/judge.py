"""Judge every fast bot without the luck of Bitcoin's direction.
1) price after the buy: middle of the book 1/5/15/30 s later, less price and fee, cents a share
2) matched random buys: the same side-less price at the same second of every other window of those days, held to the end
judge.py  ->  table per bot, 17-21 Dec (our own books, once a second)"""
import numpy as np, pandas as pd, sys, time
t0 = time.time(); W = "/home/user/audit/work/"
L = pd.read_pickle(W + "Lall.pkl"); L["start"] = L.window.str.rsplit("-", n=1).str[1].astype(int); L["series"] = L.window.str.split("-").str[2]
F = pd.read_pickle(W + "Fall.pkl")[["ts", "start", "series", "b1p", "a1p"]].dropna(how="all", subset=["b1p", "a1p"])
off = pd.read_pickle(W + "off.pkl"); win = {int(k.rsplit("-", 1)[1]) if isinstance(k, str) else k: v for k, v in np.where(off.final >= off.k, 1.0, 0.0)[off.final.notna() & off.k.notna()].__iter__() } if False else None
ok = off[off.final.notna() & off.k.notna()]; R = {(s, int(st)): float(a >= b) for s, st, a, b in zip([i.split("-")[2] for i in ok.index], [i.rsplit("-", 1)[1] for i in ok.index], ok.final, ok.k)}
FEE = .05; H = (1, 5, 15, 30); LEN = {"5m": 300, "15m": 900}
def grid(series):
    f = F[F.series == series]; st = np.array(sorted(s for s in f.start.unique() if (series, s) in R)); idx = {s: i for i, s in enumerate(st)}; n = LEN[series]
    B = np.full((len(st), n), np.nan); A = B.copy(); f = f[f.start.isin(idx)]; i = f.start.map(idx).values; sec = ((f.ts.values / 1000 - f.start.values)).astype(int); m = (sec >= 0) & (sec < n)
    B[i[m], sec[m]] = f.b1p.values[m]; A[i[m], sec[m]] = f.a1p.values[m]
    for X in (B, A):  # carry a value at most 3 s on
        for _ in range(3): Y = np.c_[np.full(len(X), np.nan), X[:, :-1]]; X[:] = np.where(np.isnan(X), Y, X)
    return st, idx, B, A, np.array([R[series, s] for s in st])
G = {s: grid(s) for s in LEN}; print("grids", {s: G[s][2].shape for s in G}, f"{time.time()-t0:.0f}s", flush=True)
def one(series, start, sec, up, price):
    """marks after the fill, and what random buys at this second and price earned per share"""
    st, idx, B, A, Y = G[series]; i = idx.get(start)
    if i is None: return None
    n = LEN[series]; b, a = (B[i], A[i]) if up else (1 - A[i], 1 - B[i]); mk = []
    for h in H:
        k = int(sec + h)
        mk.append((b[k] + a[k]) / 2 if k < n and a[k] - b[k] <= .05 else np.nan)
    lo, hi = max(0, int(sec) - 3), min(n, int(sec) + 4); r = []; c = 0
    for ask, y in ((A[:, lo:hi], Y), (1 - B[:, lo:hi], 1 - Y)):
        m = np.abs(ask - price) <= .0055; m[i] = False; r.append((m.sum(1), m.sum(1) * (y - price))); 
    n_ = r[0][0] + r[1][0]; w = np.minimum(n_, 3); q = np.where(n_ > 0, (r[0][1] + r[1][1]) / np.maximum(n_, 1), 0); 
    return mk, (w * q).sum() / w.sum() if w.sum() else np.nan, int((n_ > 0).sum())
rows = []
B_ = L[(L.side == "BUY") & L.series.isin(LEN)]
for bot, g in B_.groupby("bot"):
    for start, ser, ts, out, p, sh, fee, w, liq in zip(g.start, g.series, g.ts, g.outcome, g.price, g.shares, g.fee.fillna(0), g.win, g.liquidity):
        sec = ts / 1000 - start
        if not 0 <= sec < LEN[ser]: continue
        x = one(ser, start, sec, out == "Up", p)
        if x is None: continue
        mk, rnd, n = x; f1 = fee / sh; rows.append((bot, ser, start, sec, p, sh, liq, f1, float(out == w) - p - f1, rnd - f1, n, *[m - p - f1 for m in mk]))
X = pd.DataFrame(rows, columns=["bot", "ser", "start", "sec", "p", "sh", "liq", "fee", "res", "rnd", "n", "m1", "m5", "m15", "m30"]); X.to_pickle("/home/user/audit/judge/X.pkl"); print(len(X), f"{time.time()-t0:.0f}s")

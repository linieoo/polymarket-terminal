"""f4e's rule on the friend's 100 ms books since the exchange switch (15-21 Dec): five levels, the order meets the book `lat` ms after the signal, 3 tries 3 s apart, $20."""
import numpy as np, pandas as pd, glob, sys, pickle, os
D = "/home/user/faudit/share/books/"; CACHE = "/home/user/audit/judge/ms100.pkl"
def load():
    if os.path.exists(CACHE): return pickle.load(open(CACHE, "rb"))
    bi = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(D + "*binance*"))]).sort_values("received_ms"); T, P = bi.received_ms.values, bi.price.values
    res = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(D + "*results*"))]).set_index("start"); W = {}
    for f in sorted(glob.glob(D + "*-books*")):
        b = pd.read_csv(f)
        for s, g in b.groupby("start"):
            if s not in res.index or pd.isna(res.up_won.get(s)): continue
            i = np.searchsorted(T, [s * 1000 - 60000, s * 1000]); 
            sec = np.arange(s * 1000 - 60000, s * 1000, 1000); j = np.searchsorted(T, sec, side="right") - 1
            if i[1] - i[0] < 50 or (sec - T[j]).max() > 5000: continue
            k = P[j].mean(); t = g.t_ms.values; q = np.searchsorted(T, s * 1000 + t, side="right") - 1; age = s * 1000 + t - T[q]
            W[s] = (t, 1e4 * np.log(P[q] / k), age, g.iloc[:, 3:23].values.astype(float), int(res.up_won[s]))
    pickle.dump(W, open(CACHE, "wb")); return W
W = load()
def buy(A, side, usd, limit):
    """walk five levels: shares and dollars. A: row b1 b1q .. a5q in cents; side 1: Up asks, else Down asks = 100 - Up bids"""
    got = paid = 0.
    for l in range(5):
        p, q = (A[10 + 2 * l], A[11 + 2 * l]) if side else (100 - A[2 * l], A[2 * l + 1])
        if not (p == p) or p > limit + 1e-9: break
        n = min(q, (usd - paid) / (p / 100)); got += n; paid += n * p / 100
        if usd - paid < .01: break
    return got, paid
def run(lead=5, lo=240, hi=280, amin=60, amax=90, lat=200, usd=20., tries=3, fee=.05, late=0):
    R = []
    for s, (t, L, age, A, up) in W.items():
        i = np.searchsorted(t, lo * 1000); n = 0; nxt = 0
        while i < len(t) and t[i] <= hi * 1000 and n < tries:
            if t[i] < nxt or age[i] > 2000 or abs(L[i]) < lead: i += 1; continue
            side = int(L[i] > 0); ask = A[i, 10] if side else 100 - A[i, 0]
            if not (ask == ask) or not amin <= ask <= amax or ask <= 50: i += 1; continue
            n += 1; nxt = t[i] + 3000; j = min(np.searchsorted(t, t[i] + lat), len(t) - 1); g, c = buy(A[j], side, usd, amax)
            if g < 5: i += 1; continue
            p = c / g; m = np.searchsorted(t, [t[j] + 5000]); mid = lambda r: ((A[r, 0] + A[r, 10]) / 2 if side else 100 - (A[r, 0] + A[r, 10]) / 2) / 100
            f = fee * p * (1 - p) * g; R.append((s, t[i] / 1000, p, g, float(side == up) * g - c - f, c, float(side == up), (mid(m[0]) - p) * 100 if m[0] < len(t) else np.nan)); break
    return pd.DataFrame(R, columns=["start", "sec", "p", "sh", "pl", "cost", "win", "m5"])
def line(x): 
    r = x.pl / x.sh; return f"{len(x):4d} buys, won {x.win.mean():6.1%} at {x.p.mean():.3f}: {100*r.mean():+6.2f}c a share (t {r.mean()/r.std()*len(r)**.5:+.1f}), ${x.pl.sum():+7.1f} on ${x.cost.sum():6.0f}, 5 s later {x.m5.mean():+.1f}c" if len(x) > 3 else f"{len(x)} buys"
if __name__ == "__main__":
    st = np.array(sorted(W)); print(len(W), "windows", pd.to_datetime(st[0], unit="s"), pd.to_datetime(st[-1], unit="s"))
    for lead in (3, 5, 7):
        for lo, hi in ((180, 239), (240, 280)):
            for a in ((60, 90), (90, 97)): print(f"lead>={lead}bp {lo}-{hi}s ask {a[0]}-{a[1]}c, order 200 ms later: {line(run(lead, lo, hi, *a))}", flush=True)
    for lat in (0, 100, 500, 1000, 2000): print("f4e's rule, order", lat, "ms later:", line(run(lat=lat)))
    x = run(); b = x.start < 1797523200; print("before our recordings began (15-17 Dec 16:00):", line(x[b])); print("after:", line(x[~b]))

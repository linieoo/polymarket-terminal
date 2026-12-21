"""The safe rule on any coin from public history: Chainlink seconds, Binance seconds, taker trades. BTC from our own recordings as the control."""
import glob, io, sys
import numpy as np, pandas as pd, zstandard
C0 = (-3.22, .24, .30, .26)
def z_(p, **k): return pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(p, "rb")).read()), **k)
def rv(lx, k, w):
    n = len(lx); d = np.full(n, np.nan); d[k:] = (lx[k:] - lx[:-k]) ** 2 / k
    return pd.Series(d).rolling(w, min_periods=int(w * .3)).mean().ffill(limit=30).values
def t5(z):
    th = np.arctan(z / np.sqrt(3)); return .5 + (th + np.sin(th) * np.cos(th) * (1 + 2 / 3 * np.cos(th) ** 2)) / np.pi
def load_alt(c, D="/home/user/audit/d/alts"):
    f = lambda v: pd.concat([z_(p) for p in sorted(glob.glob(f"{D}/**/cl-{c}-{v}-*.csv.zst", recursive=True))]).drop_duplicates("time").set_index("time").price
    spot, tw = f("spot"), f("twap_60s"); bi = z_(glob.glob(f"{D}/**/bi-{c}.csv.zst", recursive=True)[0]).drop_duplicates("sec").set_index("sec").close
    T = pd.concat([z_(p) for p in sorted(glob.glob(f"{D}/**/wt-{c}-*.csv.zst", recursive=True))])
    return spot, tw, bi, T
def load_btc():
    from pxlib import load_px
    src, recv, ts, px, off = load_px()
    f = lambda k: pd.Series(px[src == k], index=ts[src == k] // 1000).groupby(level=0).last()
    off = off.dropna(); off["start"] = off.index.str.rsplit("-", n=1).str[1].astype(int); o5 = off[off.index.str.contains("-5m-")]
    tw = pd.concat([pd.Series(o5.k.values, index=o5.start.values), pd.Series(o5.final.values, index=o5.start.values + 300)]); tw = tw[~tw.index.duplicated()].sort_index()
    T = pd.read_pickle("T.pkl"); T = T[T.ser == "5m"]
    up = ((T.outcome == "Up") == (T.side.str[0] == "B")).astype(int)
    return f(0), tw, f(2), pd.DataFrame({"start": T.start, "ts": T.ts, "up_buy": up, "p": T.pb, "size": T["size"]})
def build(spot, tw, bi, c=C0, cadj=0.0, erel=1.1e-5):
    s0 = int(max(spot.index.min(), bi.index.min())); s1 = int(min(spot.index.max(), bi.index.max()))
    cl = spot.reindex(range(s0, s1 + 1)).ffill(limit=10).values; b = bi.reindex(range(s0, s1 + 1)).ffill(limit=10).values; n = len(cl)
    lx = np.log(cl); g = pd.Series(cl - b).ewm(alpha=.05, ignore_na=True).mean().values
    v = np.exp(c[0] + cadj + c[1] * np.log(rv(lx, 1, 60)) + c[2] * np.log(rv(lx, 10, 300)) + c[3] * np.log(rv(lx, 10, 5400)))
    cs = np.concatenate([[0], np.nancumsum(np.nan_to_num(cl))])
    rows = []
    for st in range(s0 // 300 * 300 + 6000, s1 - 300, 300):
        if st not in tw.index or st + 300 not in tw.index: continue
        K, fin = tw[st], tw[st + 300]; E = st + 300; t = np.arange(E - 240, E - 5); i = t - s0
        lead = b[i - 1] + g[i - 2]; e = E - s0; a0 = e - 62
        done = np.clip(np.minimum(i - 2, e - 2) - a0, 0, 60)
        A = np.where(done > 0, (cs[np.clip(a0 + done, 0, n)] - cs[a0]) / np.maximum(done, 1), 0)
        m = (done * A + (60 - done) * lead) / 60; r = E - 2 - t; rest = 60 - done; w = np.where(r > 60, r - 40, rest ** 3 / 10800)
        sd = m * np.sqrt(v[i - 2] * w + erel ** 2)
        rows.append(pd.DataFrame({"start": st, "sec": t, "left": E - t, "z": (m - K) / sd, "agree": (lead > K) == (m > K), "up": int(fin >= K), "e": (fin - m) / sd, "bp": 1e4 * (m / K - 1)}))
    R = pd.concat(rows, ignore_index=True).dropna(subset=["z"]); return R
def paid(R, T, z0, lo, hi, a, b, wait=3):
    q = R[(R.z.abs() >= z0) & R.agree & R.left.between(a, b)][["start", "sec", "z", "up"]].copy(); q["up_buy"] = (q.z > 0).astype(int)
    T = T[(T.p >= lo - 1e-9) & (T.p <= hi + 1e-9)]
    x = T.assign(sec=T.ts.astype(int) - 1).groupby(["start", "sec", "up_buy"]).agg(p=("p", "mean"), sh=("size", "sum")).reset_index()
    out = []
    for k in range(1, wait + 1):
        y = q.assign(sec=q.sec + k).merge(x, on=["start", "sec", "up_buy"]); y["k"] = k; out.append(y)
    y = pd.concat(out).sort_values(["start", "sec", "k"]).drop_duplicates("start"); y["won"] = y.up_buy == y.up; y["r"] = y.won / y.p - 1 - .05 * (1 - y.p)
    return y
def report(name, spot, tw, bi, T, cadj=None):
    R = build(spot, tw, bi)
    x = R[(R.left >= 30) & (R.sec % 10 == 0)]; half = x.start.median(); s1 = x[x.start < half].e.std(); s2 = x[x.start >= half].e.std()
    if cadj is None: cadj = max(0.0, 2 * np.log(np.sqrt((x[x.start < half].e ** 2).clip(upper=16).mean())))
    print(f"=== {name}: {R.start.nunique()} windows; sd of standardised error, first/second half {s1:.2f}/{s2:.2f}; level shift used {cadj:+.2f}")
    R = build(spot, tw, bi, cadj=cadj)
    for z0 in (1.75, 2, 2.5):
        X = R[(R.z.abs() >= z0) & R.agree & R.left.between(20, 120)].drop_duplicates("start"); print(f"  prices only z>={z0} 20-120 s: lost {int(((X.z > 0) != (X.up == 1)).sum())}/{len(X)}", end="")
    print()
    mid = R.start.median()
    for z0, lo, hi, a, b in ((2, .90, .99, 20, 120), (2, .90, .99, 10, 240), (1.75, .90, .98, 20, 240), (1.5, .70, .90, 20, 240), (2.5, .90, .99, 10, 240)):
        y = paid(R, T, z0, lo, hi, a, b); h = y.start < mid
        print(f"  z>={z0} paid {lo}-{hi} {a}-{b}s: {len(y)} windows, lost {int((~y.won).sum())}, avg {y.p.mean():.4f}, ret {100*y.r.mean():+.2f}% (halves {100*y.r[h].mean():+.2f}/{100*y.r[~h].mean():+.2f}), median $ traded then {(y.p*y.sh).median():.0f}")
    return R
if __name__ == "__main__":
    for c in sys.argv[1:]:
        d = load_btc() if c == "btc" else load_alt(c); report(c, *d)

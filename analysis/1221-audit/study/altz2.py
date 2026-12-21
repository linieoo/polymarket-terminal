"""The banded safe rule at prices real takers paid 1-3 s after the signal, any coin, with the 3 s exit at the model's own fair price less 2c.
python3 altz2.py btc | eth sol xrp | p0"""
import glob, sys, numpy as np, pandas as pd
import altz
B = ((.7999, .95, 1.5), (.95, .98, 1.75), (.98, .99, 2.0)); G1 = ((.8999, .99, 2.0),)
def lasting(R, n):
    g = R.groupby('start', sort=False).z; sg = np.sign(R.z.values)
    mn = g.rolling(n, min_periods=n).min().reset_index(level=0, drop=True).values; mx = g.rolling(n, min_periods=n).max().reset_index(level=0, drop=True).values
    return np.where(sg > 0, mn, -mx)
def paid(R, T, bands, a, b, wait=3, ex=True, d0=1, hold=0):
    if hold: R = R.assign(z0=R.z, z=np.sign(R.z) * np.maximum(lasting(R, hold + 1), 0))
    zmin = min(z for *_, z in bands); q = R[(R.z.abs() >= zmin) & R.agree & R.left.between(a, b)][["start", "sec", "left", "z", "up"]].copy(); az = q.z.abs().values
    q["lim"] = np.max([np.where(az >= z, hi, 0) for lo, hi, z in bands], axis=0); q["up_buy"] = (q.z > 0).astype(int)
    lo0 = min(l for l, *_ in bands); T = T[(T.p > lo0) & (T.p <= .99 + 1e-9)]
    x = T.assign(sec=T.ts.astype(int) - 1); out = []
    for k in range(d0, wait + 1):
        y = q.assign(ssec=q.sec, sec=q.sec + k).merge(x[["start", "sec", "up_buy", "p", "size", "ts"]], on=["start", "sec", "up_buy"]); out.append(y[y.p <= y.lim + 1e-9].assign(k=k))
    y = pd.concat(out).sort_values(["start", "ssec", "k", "ts"], kind="stable").drop_duplicates("start").copy()
    y["won"] = (y.up_buy == y.up).astype(float); y["val"] = y.won; y["sold"] = 0
    if ex:
        G = {s: g for s, g in (R.assign(z=R.z0) if hold else R)[R.start.isin(y.start)].groupby("start")}; val = []; sold = []
        for r in y.itertuples():
            g = G[r.start]; sg = 1 if r.up_buy else -1; zz = sg * g.z.values; k = (g.sec.values > r.sec) & (g.left.values > 5); c = (zz < -.5) & k
            i = np.nonzero(c & np.roll(c, 1) & np.roll(c, 2) & np.roll(c, 3))[0]
            if len(i): p = max(0.0, altz.t5(zz[i[0]]) - .02); val.append(p - .05 * p * (1 - p)); sold.append(1)
            else: val.append(r.won); sold.append(0)
        y["val"] = val; y["sold"] = sold
    y["r"] = y.val / y.p - 1 - .05 * (1 - y.p); return y
def line(nm, y, mid=None):
    t = y.r.mean() / y.r.std() * len(y) ** .5 if len(y) > 2 else 0; h = "" if mid is None else f" halves {100*y.r[y.start<mid].mean():+.2f}/{100*y.r[y.start>=mid].mean():+.2f}"
    print(f"  {nm}: {len(y)} windows, wrong {int((y.won==0).sum())}, sold {int(y.sold.sum())} (winners {int((y.sold.eq(1)&y.won.eq(1)).sum())}), paid {y.p.mean():.4f}, {100*y.r.mean():+.2f}%/buy t {t:.1f}, total {y.r.sum():+.2f} stakes{h}", flush=True)
def go(name, spot, tw, bi, T, cadj=0.0, lo=None, hi=None):
    R = altz.build(spot, tw, bi, cadj=cadj)
    if lo: R = R[(R.start >= lo) & (R.start < hi)]
    have = set(T.start.unique()); R = R[R.start.isin(have)]; mid = R.start.median(); print(f"=== {name}: {R.start.nunique()} windows with trades")
    for nm, bd, a, b in (("g1 z2 .90-.99 20-120", G1, 20, 120), ("g2 z2 .90-.99 10-240", G1, 10, 240), ("g5 bands 20-120", B, 20, 120), ("g6 bands 10-240", B, 10, 240)):
        for h in (0, 3): line(nm + (f" held {h} s" if h else ""), paid(R, T, bd, a, b, hold=h), mid)
    return R
if __name__ == "__main__":
    for c in sys.argv[1:]:
        if c in ("btc", "p0"):
            spot, tw, bi, T = altz.load_btc()
            if c == "p0":
                T = pd.concat([altz.z_(p) for p in sorted(glob.glob("/home/user/audit/d/**/alts-p0/**/wt-btc-*.csv.zst", recursive=True) + glob.glob("/home/user/audit/d/alts-p0/wt-btc-*.csv.zst"))]).drop_duplicates()
            go(c, spot, tw, bi, T)
        else:
            d = altz.load_alt(c); go(c, *d)

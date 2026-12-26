"""g rules replayed on our own recorded book since 21 Dec (feat rows of the fast bots, about two a second): margin over the table's chance, bought at the offer 0.25 s+ later.  python g_feat.py build | (rules)"""
import sys, glob, io, time, numpy as np, pandas as pd, zstandard
D = "/home/user/audit/d/alltrades1226"; sys.path[:0] = ["/home/user/ad/analysis/1221-night", "/home/user/audit/scripts", "/home/user/polymarket-terminal/src"]
from polysim.strategy.fair import WRONG
def t5(z): th = np.arctan(z / np.sqrt(3)); return .5 - (th + np.sin(th) * np.cos(th) * (1 + 2 / 3 * np.cos(th) ** 2)) / np.pi
def wrong(z, left):
    left = np.clip(left, 10, 240); z = np.minimum(np.abs(z), 6); tail = np.clip(t5(z), 1e-6, .5); a = np.log(tail / (1 - tail)); u = np.log(left / 60); e = np.maximum(0, 60 - left) / 60
    return 1 / (1 + np.exp(-sum(k * v for k, v in zip(WRONG, (1., a, a * u, a * u * u, z, z * u, z * z, u, u * u, e, z * e)))))
def corrected(X, err=.6, floor=4e-5):
    """the g bots' own spread (volatility model 2, see fair.TwapModel) from the Chainlink price of every second"""
    sec = (X.ts.values // 1000); sp = pd.Series(X.spot.values, index=sec); sp = sp[sp.notna()].groupby(level=0).last(); g = np.arange(sp.index[0], sp.index[-1] + 1); l = np.log(sp.reindex(g).ffill().values)
    rv = []
    for (step, span), us in zip(((1, 60), (10, 300), (10, 5400)), (3.6e-9, 7.3e-9, 9.7e-9)):
        d = np.r_[np.zeros(step), (l[step:] - l[:-step]) ** 2] / step; rv.append(np.maximum(pd.Series(d).rolling(span, min_periods=1).mean().values, us / 50))
    c, a, b, d = -3.22, .24, .30, .26; sig = np.maximum(np.exp(.5 * (c + a * np.log(rv[0]) + b * np.log(rv[1]) + d * np.log(rv[2]))), floor)
    s2 = sig[np.clip(sec - g[0] - 1, 0, None)]; r = X.secs_left.values - 2; rest = np.clip(r, 0, 60); var = np.where(r > 60, r - 60 + 20, rest ** 3 / (3 * 3600.))
    X = X.copy(); X["sd2"] = np.sqrt((X.spot.values * s2) ** 2 * var + err ** 2); return X
if sys.argv[1:] == ["build"]:
    L = []
    for f in sorted(glob.glob(D + "/feat-*.csv.zst")):
        x = pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(f, "rb")).read()), usecols=["ts", "start", "series", "secs_left", "spot", "k", "k_src", "k_official", "mean", "sd", "spot_age_ms", "book_age_ms", "b1p", "b1s", "a1p", "a1s", "sigma"]); L.append(x[x.series == "5m"])
    X = pd.concat(L, ignore_index=True).drop_duplicates(["start", "ts"]).sort_values(["start", "ts"]); X = X[X["mean"].notna() & X.k.notna()]; X.to_pickle("newout/feat5m.pkl"); print(len(X), "rows", X.start.nunique(), "windows", X.k_src.value_counts().to_dict()); print(X.groupby("start").ts.diff().describe().round(0).to_string())
else:
    OLD = sys.argv[1:2] == ["old"]; X = pd.read_pickle("newout/feat5m_old.pkl" if OLD else "newout/feat5m.pkl"); P = pd.read_pickle("newout/pos.pkl"); x = P[(P.svc == "fast") & P.win.notna() & P.slug.notna() & P.slug.str.contains("-5m-", na=False) & P["yes"].notna()]
    res = (x["yes"] == x.win).groupby(x.slug.str[-10:].astype(int)).mean()
    X = X[X.sd > 0]; X = corrected(X); X = X[X.k_src != "own"]; X["z"] = (X["mean"] - X.k) / X.sd2; last = X.groupby("start").last(); own = (last["mean"] > last.k).astype(float); ok = last.secs_left < 8
    y = res.reindex(last.index); k = y.notna() & ok; print("result by our own price against the real one:", int((own[k] != y[k]).sum()), "different of", int(k.sum())); y = y.fillna(own.where(ok)); y = X.drop_duplicates("start").set_index("start").win.astype(float) if OLD else y; X["up"] = X.start.map(y); X = X[X.up.notna()]
    us = pd.to_datetime(X.start, unit="s", utc=True).dt.tz_convert("America/New_York"); X["us"] = (us.dt.weekday < 5) & (us.dt.hour == 9) & (us.dt.minute >= 30)
    s = np.sign(X.z.values); X["ask"] = np.where(s > 0, X.a1p, 1 - X.b1p); X["askn"] = np.where(s > 0, X.a1p.shift(-1), 1 - X.b1p.shift(-1)); X["nextok"] = (X.start.shift(-1) == X.start) & (X.ts.shift(-1) - X.ts < 2500); X["won"] = np.where(s > 0, X.up, 1 - X.up); X["az"] = np.abs(X.z); X["w"] = 1 - wrong(X.az.values, X.secs_left.values)
    X = X[X.ask.notna() & (X.spot_age_ms.fillna(9e9) < 3000 if X.spot_age_ms.notna().any() else True)]
    nW = X.start.nunique(); print(nW, "windows", time.strftime("%d %b %H:%M", time.gmtime(X.start.min())), "to", time.strftime("%d %b %H:%M", time.gmtime(X.start.max())))
    fee = lambda p: .05 * p * (1 - p); X["me"] = X.w - X.ask - fee(X.ask); Z95 = np.where(X.ask <= .95, 1.5, np.where(X.ask <= .98, 1.75, 2.))
    def go(name, m, z0=None, lo=.8, hi=.98, l0=10, l1=240, me1=9.):
        base = X[(X.az >= (Z95 if z0 is None else z0)) & (X.ask >= lo) & (X.ask <= hi) & (X.secs_left >= l0) & (X.secs_left <= l1) & (~X.us) & ((X.me >= m) if m is not None else True) & (X.me < me1)]
        out = []
        for late in (0, 1):
            if late:
                lim = np.minimum(hi, base.w - (m or 0) - fee(base.ask)); b = base[base.nextok & (base.askn <= lim + 1e-9)]; q = b.askn
            else: b, q = base, base.ask
            b = b.assign(q=q).drop_duplicates("start"); r = b.won - b.q - fee(b.q); pct = r / b.q
            out.append(f"{len(b):4d} buys at {100 * b.q.mean():4.1f}c, lost {int((b.won == 0).sum()):3d} (table {100 * (1 - b.w.mean()):4.1f}%, real {100 * (1 - b.won.mean()):4.1f}%) {100 * pct.mean():+5.2f}% t {pct.mean() / pct.std() * len(b) ** .5:+4.1f}" if len(b) > 5 else f"{len(b)} buys")
        print(f"{name:34s} at once: {out[0]} | 1 s later: {out[1]}")
    for m in (None, 0, .01, .015, .02, .03, .04, .05): go(f"g8 rule, margin {m}", m)
    for z in (1., .5, 0.): 
        for m in (.015, .02, .03, .04, .06): go(f"z>={z}, 50-98c, margin {m}", m, z, .5)
    for a, b_ in ((10, 60), (60, 120), (120, 180), (180, 240)): go(f"z>=1, 60-98c, 3c+, {a}-{b_} s", .03, 1., .6, l0=a, l1=b_)

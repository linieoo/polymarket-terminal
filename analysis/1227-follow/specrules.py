"""Rules on all takers' trades that need no wallet record, or only 'never seen before': new wallets with big bets, what follows a big trade, plain prices by hours before the end.   Used by hand: import specrules"""
import numpy as np, pandas as pd, spectest as Z
DAY = 86400.
def orders(T, gap=600):
    """a wallet's trades on one side of one market, at most GAP seconds apart, are one order: first price, average price, last price, dollars, time of its last trade"""
    X = T.sort_values(["w", "ev", "mk", "side", "ts"], kind="stable"); k = X[["w", "ev", "mk", "side"]].to_numpy(); new = np.ones(len(X), bool); new[1:] = (k[1:] != k[:-1]).any(1) | (np.diff(X.ts.to_numpy()) > gap); X = X.assign(o=np.cumsum(new), q=X.usd / X.c)
    O = X.groupby("o").agg(w=("w", "first"), ev=("ev", "first"), mk=("mk", "first"), side=("side", "first"), c0=("c", "first"), c1=("c", "last"), usd=("usd", "sum"), q=("q", "sum"), t0=("ts", "first"), ts=("ts", "last"), won=("won", "first"), fee=("fee", "mean"), n=("c", "size"), bought=("bought", "mean")); O["c"] = O.usd / O.q
    return O.drop(columns="q").sort_values("ts").reset_index(drop=True)
def fresh(O, warm=60):
    """orders with what was known of the wallet before: number of orders, of questions, dollars, age in days since we first saw it; the first WARM days are left out"""
    O = O.sort_values("t0"); g = O.groupby("w"); O = O.assign(k=g.cumcount(), before=g.usd.cumsum() - O.usd, age=(O.t0 - g.t0.transform("first")) / DAY); return O[O.t0 > O.t0.min() + warm * DAY]
def drift(T, O, W=(5, 30, 120, 720), lo=.03, hi=.95):
    """price of the next taker's trade on the same side and on the other side, W minutes after an order"""
    O = O[(O.c1 >= lo) & (O.c1 <= hi)].copy(); t = T[T.ev.isin(O.ev.unique())][["ev", "mk", "side", "ts", "c", "fee"]].copy(); t["ts"] = t.ts.astype("float64"); t = t.sort_values("ts")
    for w in W:
        O["at"] = O.ts + 60. * w; O = O.sort_values("at")
        for name, s in (("same", O.side), ("other", 1 - O.side)):
            r = pd.merge_asof(O[["at", "ev", "mk"]].assign(side=s.astype(t.side.dtype)), t, left_on="at", right_on="ts", by=["ev", "mk", "side"], direction="forward", tolerance=DAY); O[f"{name}{w}"] = r.c.to_numpy(); O[f"f{name}{w}"] = r.fee.to_numpy()
    return O
def money(O, w, name="same", stake=20., most=200., lo=.03, hi=.95):
    """dollars of buying that side at that price and holding to the end"""
    p = O[f"{name}{w}"]; ok = p.between(lo, hi) & O.won.notna(); p, f = p[ok], O[f"f{name}{w}"][ok]; won = O.won[ok] if name == "same" else 1 - O.won[ok]; st = np.minimum(stake, most * p); return pd.DataFrame(dict(ev=O.ev[ok], ts=O.ts[ok], st=st, pn=st * (won - p - f) / p, p=p))
def tell(name, r):
    if len(r) < 10: return f"{name}: {len(r)} buys"
    q = r.groupby("ev").pn.sum(); w = r.groupby(r.ts // (7 * DAY)).pn.sum(); t = lambda s: s.mean() / s.std() * len(s) ** .5 if len(s) > 2 else 0; days = (r.ts.max() - r.ts.min()) / DAY + 1
    h = r.ts > r.ts.median(); part = lambda x: 100 * x.pn.sum() / x.st.sum()
    return f"{name}: {len(r):6d} buys {len(q):5d} questions at {r.p.mean():.2f}: {part(r):+5.1f}% (halves {part(r[~h]):+5.1f} {part(r[h]):+5.1f}) ${r.pn.sum() / days:+6.1f} a day, t {t(q):+.1f} by question {t(w):+.1f} by week"
def plain(T, EV, hours=(1, 3, 6, 12, 24, 48, 96, 168), bins=(.03, .06, .1, .15, .2, .3, .4, .5, .6, .7, .8, .85, .9, .94, .97)):
    """first taker's trade of a side after H hours before the question was decided: price zones by kind"""
    e = EV.set_index("ev"); X = T[T.won.notna()]; left = (X.ev.map(e.done) - X.ts) / 3600; out = []
    for h in hours:
        x = X[(left <= h) & (left > h * .5)].sort_values("ts").drop_duplicates(["ev", "mk", "side"]); st = np.minimum(20., 200 * x.c); out.append(pd.DataFrame(dict(h=h, ev=x.ev, ts=x.ts, cat=x.ev.map(e.cat), side=x.side, z=pd.cut(x.c, bins), st=st, pn=st * (x.won - x.c - x.fee) / x.c, p=x.c)))
    return pd.concat(out)
def persist(T, EV, least=5, tmin=1.5, group="cat"):
    """by kind: wallets good in the first half of the questions, what they make in the second half, against all others"""
    X = T[T.won.notna()]; e = EV.set_index("ev"); X = X.assign(pn=X.usd * (X.won - X.c - X.fee) / X.c, g=X.ev.map(e[group])); w = X.groupby(["g", "w", "ev"], observed=True).agg(pn=("pn", "sum"), usd=("usd", "sum")).reset_index(); w["done"] = w.ev.map(e.done); out = []
    for g, d in w.groupby("g", observed=True):
        q = d.drop_duplicates("ev").sort_values("done"); first = set(q.ev[:len(q) // 2]); a, b = d[d.ev.isin(first)], d[~d.ev.isin(first)]; s = a.groupby("w").pn.agg(["sum", "mean", "std", "count"]); s["t"] = s["mean"] / s["std"].clip(lower=1) * s["count"] ** .5
        good = s[(s["count"] >= least) & (s.t > tmin) & (s["sum"] > 200)].index; bad = s[(s["count"] >= least) & (s.t < -tmin) & (s["sum"] < -200)].index; r = dict(kind=g, questions=len(q), trades=int((X.g == g).sum()), usd_m=round(d.usd.sum() / 1e6, 1), all_takers=round(100 * d.pn.sum() / d.usd.sum(), 1))
        for name, who in (("good", good), ("bad", bad)):
            x = b[b.w.isin(who)]; z = x.groupby("ev").pn.sum(); y = x.groupby("w").pn.sum(); r.update({name: len(who), f"{name}_still": len(y), f"{name}_up": int((y > 0).sum()), f"{name}_usd": round(x.pn.sum()), f"{name}_pct": round(100 * x.pn.sum() / max(x.usd.sum(), 1), 1), f"{name}_t": round(z.mean() / z.std() * len(z) ** .5, 1) if len(z) > 2 else 0})
        out.append(r)
    return pd.DataFrame(out).sort_values("usd_m", ascending=False)
def style(T, EV, who, group="cat", kind=None):
    """how the wallets in WHO trade in a kind: questions, dollars, result, price, hours before the end, first-outcome share, markets and orders a question"""
    e = EV.set_index("ev"); X = T[T.w.isin(who) & T.won.notna()]; X = X.assign(pn=X.usd * (X.won - X.c - X.fee) / X.c, g=X.ev.map(e[group]), left=(X.ev.map(e.done) - X.ts) / 3600); X = X if kind is None else X[X.g == kind]; q = X.groupby(["w", "ev"]).pn.sum().groupby("w").agg(["mean", "std", "count"]); O = orders(X); oq = O.groupby(["w", "ev"]).size().groupby("w").mean(); mq = X.drop_duplicates(["w", "ev", "mk"]).groupby(["w", "ev"]).size().groupby("w").mean()
    f = lambda d: pd.Series(dict(usd=d.usd.sum(), pn=d.pn.sum(), pct=100 * d.pn.sum() / d.usd.sum(), price=(d.usd.sum() / (d.usd / d.c).sum()), hours=d.left.median(), yes=(d.usd * (d.side == 0)).sum() / d.usd.sum(), bought=(d.usd * d.bought).sum() / d.usd.sum(), last=d.ts.max())); r = X.groupby("w").apply(f, include_groups=False)
    return r.assign(questions=q["count"], t=q["mean"] / q["std"] * q["count"] ** .5, orders=oq, markets=mq, last=pd.to_datetime(r["last"], unit="s").dt.date).sort_values("pn", ascending=False)

"""When do the long shots in the hourly strikes pay? Past month (first / late test), by hour, weekday, recent moves of the coin."""
import numpy as np, pandas as pd, time, glob
P = pd.read_pickle("/home/user/slowcheck/pasthold.pkl"); P = P[(P.rule == "4c") & (P.kind == "hourly strikes")].copy()
M = {}
for c in ("btc", "eth"):
    a = np.concatenate([np.load(f) for f in sorted(glob.glob(f"/home/user/audit/d/bin1m/{c.upper()}USDT-2026-1[12].npy"))]); M[c] = pd.Series(a[:, 4], index=(a[:, 0] / (1000 if a[0, 0] > 1e11 else 1)).astype(np.int64)); print(c, a.shape, pd.to_datetime(M[c].index[-1], unit="s"))
def vol(c, t, mins):
    s = M[c]; i = np.searchsorted(s.index.values, t) - 1; x = np.log(s.values[max(0, i - mins):i + 1]); return np.sqrt((np.diff(x) ** 2).mean()) * 1e4 if len(x) > 3 else np.nan
P["v15"] = [vol(c, t, 15) for c, t in zip(P.coin, P.ts)]; P["v60"] = [vol(c, t, 60) for c, t in zip(P.coin, P.ts)]; P["v1d"] = [vol(c, t, 1440) for c, t in zip(P.coin, P.ts)]; P["r"] = P.v15 / P.v1d; P["r60"] = P.v60 / P.v1d
P["ny"] = [time.gmtime(t - 18000) for t in P["T"]]; P["hr"] = [x.tm_hour // 4 * 4 for x in P.ny]; P["wd"] = ["weekend" if x.tm_wday >= 5 else "weekday" for x in P.ny]
def j(g):
    if len(g) < 12: return f"{len(g):4d}".ljust(38)
    r = g.pnl.sum() / g.put.sum(); u = g.pnl.groupby(g["T"]).sum(); return f"{len(g):4d} {100 * r:+6.1f}% t {u.sum() / np.sqrt((u ** 2).sum()):+4.1f} ${g.pnl.sum() / 30:+5.1f}/d".ljust(38)
for side in ("behind", "leader"):
    g0 = P[P.side == side]; print("\n" + side + " in the hourly strikes".ljust(30), "first".ljust(38), "2 s late")
    for nm, by in (("hour NY", g0.hr), ("day", g0.wd), ("coin", g0.coin), ("last 15 min against the day", pd.cut(g0.r, [0, .6, .9, 1.3, 2, 99])), ("last hour against the day", pd.cut(g0.r60, [0, .6, .9, 1.3, 2, 99])), ("day's volatility bp a minute", pd.cut(g0.v1d, [0, 4, 6, 8, 12, 99])), ("minutes left", pd.cut(g0.left, [0, 15, 30, 45, 60, 120])), ("week", [time.strftime("%W", x) for x in g0.ny])):
        for k, g in g0.groupby(by, observed=True): print(f"  {nm:28} {str(k):14}", *[j(g[g.test == t]) for t in ("first", "late")])

"""Our forecast of the coins' moves against what came, on two years of minutes: ordinary days, holidays, the days around Christmas.
volhist.py COIN -> ratio of realized to forecast variance (sum of squared minute returns), normal = 1"""
import sys, glob, math, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/polymarket-terminal/src")
from polysim.leadtab import HORIZONS, LEAD, WINDOWS
from polysim.slowtab import TABLES
from zoneinfo import ZoneInfo
def series(coin):
    fs = sorted(glob.glob(f"/home/user/audit/d/bin1m/{coin.upper()}USDT-*.npy"), key=lambda f: f.split("USDT-")[1])
    A = np.concatenate([np.load(f)[:, [0, 4]] for f in fs]); A = A[np.argsort(A[:, 0], kind="stable")]; A = A[np.r_[True, np.diff(A[:, 0]) > 0]]
    t = A[:, 0].astype(np.int64); g = np.arange(t[0], t[-1] + 60, 60); c = np.full(len(g), np.nan); c[(t - t[0]) // 60] = A[:, 1]
    return g, pd.Series(c).ffill().values
def table(coin, horizons=(15, 30, 55, 120, 270), every=15):
    g, c = series(coin); r2 = np.r_[0, np.diff(np.log(c))] ** 2
    idx = pd.to_datetime(g, unit="s", utc=True).tz_convert("America/New_York"); cell = idx.dayofweek.values * 48 + idx.hour.values * 2 + idx.minute.values // 30
    sea = np.asarray(TABLES[coin]["season"])[cell]; cum = np.r_[0, np.cumsum(r2 / sea)]; raw = np.r_[0, np.cumsum(r2)]; cs = np.r_[0, np.cumsum(sea)]
    T = LEAD[coin]; n = np.arange(WINDOWS[-1] + 5, len(g) - max(horizons) - 1); n = n[g[n] % (every * 60) == 0]  # n = minutes finished before the moment g[n]
    F = np.stack([np.log((cum[n] - cum[n - w]) / w + T["eps"]) for w in WINDOWS], 1); out = dict(ts=g[n], ny=idx[n])
    lh = np.log(HORIZONS)
    for h in horizons:
        j = np.searchsorted(lh, math.log(h), side="right"); j = min(max(j, 1), len(lh) - 1); w = (math.log(h) - lh[j - 1]) / (lh[j] - lh[j - 1])
        b = np.asarray(T["b"][j - 1]) * (1 - w) + np.asarray(T["b"][j]) * w
        out[f"fc{h}"] = np.exp(b[0] + F @ b[1:]) * (cs[n + h] - cs[n]); out[f"rv{h}"] = raw[n + h] - raw[n]; out[f"mv{h}"] = np.log(c[n + h - 1] / c[n - 1]) ** 2
    for k, w in enumerate(WINDOWS): out[f"x{w}"] = F[:, k]
    return pd.DataFrame(out)
if __name__ == "__main__":
    for coin in sys.argv[1:] or ["btc"]:
        D = table(coin); D["date"] = D.ny.dt.date.astype(str); D["dow"] = D.ny.dt.dayofweek
        for h in (15, 55): D[f"q{h}"] = D[f"rv{h}"] / D[f"fc{h}"]; D[f"m{h}"] = (D[f"mv{h}"] / D[f"fc{h}"]).clip(upper=30)
        base = {h: D[f"rv{h}"].sum() / D[f"fc{h}"].sum() for h in (15, 55)}; print(coin, "all days: rv/forecast", {h: round(v, 2) for h, v in base.items()}, "median", {h: round(D[f"q{h}"].median(), 2) for h in (15, 55)}, "squared move/forecast", {h: round(D[f"m{h}"].mean(), 2) for h in (15, 55)})
        day = D.groupby("date").agg(q=("q55", "median"), m=("m55", "mean"), fc=("fc55", "mean"), rv=("rv55", "mean"))
        med = D.q55.median(); mm = D.m55.mean()
        def show(nm, sel):
            g = day.loc[[d for d in sel if d in day.index]]
            if len(g): print(f"  {nm:34s} {len(g):3d} days: hour's moves against forecast, median {100*np.sqrt(g.q.mean()/med)-100:+5.1f}% (day sd {100*np.sqrt(g.q/med).std():.0f}), squared move {g.m.mean()/mm:.2f}")
        dr = lambda a, b: [str(x.date()) for x in pd.date_range(a, b)]
        show("23 Dec 2025 - 2 Jan 2026", dr("2025-12-23", "2026-01-02")); show("  24-26 Dec 2025", dr("2025-12-24", "2025-12-26")); show("  20-23 Dec 2025", dr("2025-12-20", "2025-12-23"))
        hol = ["2025-02-17", "2025-04-18", "2025-05-26", "2025-06-19", "2025-07-04", "2025-09-01", "2025-11-27", "2025-11-28", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-11-27"]
        show("other days without Wall Street", hol); show("ordinary Mon-Fri", [d for d in day.index if pd.Timestamp(d).dayofweek < 5 and d not in hol]); show("Sat", [d for d in day.index if pd.Timestamp(d).dayofweek == 5]); show("Sun", [d for d in day.index if pd.Timestamp(d).dayofweek == 6])
        for a, b in (("2025-12-20", "2026-01-04"),): print("  ", " ".join(f"{d[5:]}:{100*math.sqrt(day.q[d]/med)-100:+.0f}%" for d in dr(a, b) if d in day.index))
        print("  ", " ".join(f"{d[5:]}:{100*math.sqrt(day.q[d]/med)-100:+.0f}%" for d in hol if d in day.index))
        print("  Dec 2026:", " ".join(f"{d[8:]}:{100*math.sqrt(day.q[d]/med)-100:+.0f}%" for d in day.index if d >= "2026-12-08"))

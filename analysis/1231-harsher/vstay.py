"""v4b's real paper buys against the tape of best offers (a row every 5 s, 22-30 Dec): were the shares still there, what if we had come later?"""
import pandas as pd, numpy as np, pickle, glob
F, S, M = pd.read_pickle("v4b.pkl"); T = [(a, None, r) for a, r in pd.read_pickle("vtape.pkl")]
ts = np.array([x[0] for x in T]); print(len(T), "rows,", pd.to_datetime(ts[0], unit="s"), "-", pd.to_datetime(ts[-1], unit="s")); out = []
for x in F:
    a, px, sh = x["ts"] / 1000, x["price_u"] / 1e6, x["size_u"] / 1e6; w = S.get(x["asset"], {}).get("winner"); yes = x["asset"] == x["market_info"]["yes"] if "market_info" in x else None
    if yes is None: continue
    o = dict(ts=a, slug=x["slug"], px=px, limit=x["limit"], fair=x["fair"], sh=sh, win=float(bool(w)), yes=yes, t=pd.to_datetime(a, unit="s", utc=True).tz_convert("America/New_York").strftime("%m-%d %H:%M:%S"))
    for k in (-5, 0, 5, 15, 30, 60, 120, 300, 600):
        i = np.searchsorted(ts, a + k) if k >= 0 else np.searchsorted(ts, a) - 1
        if 0 <= i < len(T) and abs(ts[i] - a - k) < 12 and x["slug"] in T[i][2]:
            f, b, bd, q, qd = T[i][2][x["slug"]]
            ask, usd, fair = (q, qd, f) if yes else (None if b is None else round(1 - b, 4), None if b is None else bd / b * (1 - b), 1 - f)
            o[f"ask{k}"], o[f"usd{k}"], o[f"fair{k}"] = ask, usd, fair
    out.append(o)
X = pd.DataFrame(out); X.to_pickle("vstay.pkl"); X = X[X.ask0.notna()]; print(len(X), "buys with a tape; paid", X.px.mean().round(3), "won", X.win.mean().round(2), "earned a share", f"{100 * (X.win - X.px).mean():.1f}c; dollars at the best offer when we bought (middle):", X["usd0"].median(), "| 10% point", X["usd0"].quantile(.1).round(1))
for k in (0, 5, 15, 30, 60, 120, 300, 600):
    y = X[X[f"ask{k}"].notna()]; there = y[f"ask{k}"] <= y.limit + 1e-9; rule = (y[f"fair{k}"] - y[f"ask{k}"] - .01 * y[f"ask{k}"] * (1 - y[f"ask{k}"]) >= .02) & y[f"ask{k}"].between(.6, .98)
    print(f"  {k:3} s later ({len(y)}): still offered at our price or cheaper {100 * there.mean():.0f}%, those earned {100 * (y.win - y[f'ask{k}'])[there].mean():+.1f}c a share, the gone ones {100 * (y.win - y.px)[~there].mean():+.1f}c | best offer moved {100 * (y[f'ask{k}'] - y.px).mean():+.1f}c | buying then under the same rule: {rule.sum()} buys {100 * (y.win - y[f'ask{k}'])[rule].mean():+.1f}c | at any price then: {100 * (y.win - y[f'ask{k}']).mean():+.1f}c")

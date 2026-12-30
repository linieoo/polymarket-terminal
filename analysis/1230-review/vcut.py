"""The v bots, all settled positions since their start: by kind and side, coin, price, gap, day.  python vcut.py BOTS [since unix]"""
import sys, numpy as np, pandas as pd, re
N = pd.read_pickle("/home/user/r30/out/pos.pkl"); B = pd.read_pickle("/home/user/r30/out/buys.pkl"); B = B[B.svc.isin(["slow", "far"])]
f = B.sort_values("ts").groupby(["bot", "asset"]).agg(fair=("fair", "first"), px0=("px", "first"), left_h=("left_h", "first")).reset_index()
X = N[N.svc.isin(["slow", "far"]) & ~N.open].merge(f, on=["bot", "asset"], how="left"); X["paid"] = X.cost / X.sh; X["gap"] = X.fair - X.px0 - .01 * X.px0 * (1 - X.px0); X["fx"] = X.fair; X["ahead"] = np.where(X.fx >= .5, "ahead", "behind"); X["ny"] = pd.to_datetime(X.t0 / 1000 - 5 * 3600, unit="s")
def endof(p):
    if p.end == p.end and p.end: return int(p.end)
    m = re.search(r"-(\d+)([mh])-(\d{10})$", p.slug if isinstance(p.slug, str) else "")
    return int(m[3]) + int(m[1]) * (60 if m[2] == "m" else 3600) if m else int((p.tend if p.tend == p.tend and p.tend else p.t0) // 1000 // 300 * 300)
X["e"] = [endof(p) for p in X.itertuples()]
def one(x):
    ev = x.groupby("e").pnl.sum(); st = x.cost.sum(); return f"{len(x):4d}/{len(ev):3d} ends ${st:6.0f} {x.pnl.sum():+6.0f} ({100 * x.pnl.sum() / st if st else 0:+5.1f}%, t {ev.sum() / max(1e-9, np.sqrt((ev ** 2).sum())):+.1f})"
def cut(x, by, n): print(f"  {n:7}", " | ".join(f"{k}: {one(z)}" for k, z in x.groupby(by, observed=True)))
if __name__ == "__main__":
    since = float(sys.argv[2]) if len(sys.argv) > 2 else 0
    for b in sys.argv[1].split(","):
        x = X[(X.bot == b) & (X.t0 / 1000 >= since)]; print("==", b, one(x))
        cut(x, [x.kind, x.ahead], "kind"); cut(x, [x.coin, x.ahead], "coin"); cut(x, pd.cut(x.paid, [0, .15, .3, .5, .6, .7, .8, .9, 1]), "price"); cut(x, pd.cut(x.gap, [-1, .03, .04, .05, .07, .1, 1]), "gap"); cut(x, x.ny.dt.day, "day")

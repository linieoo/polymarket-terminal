"""g8's rule on past five-minute windows (1 Nov - 14 Dec, prices real takers paid) by how calm the hour was against the week's usual."""
import numpy as np, pandas as pd, glob, sys, time
t0 = time.time(); sys.path[:0] = ["/home/user/ad/analysis/1221-night", "/home/user/audit/scripts"]; sys.argv = ["x", "5m"]
import sixwk as s
X, W, Z, Ls = s.prep("5m", 300); print(len(W), "windows", round(time.time() - t0), "s")
f = sorted(x for x in glob.glob("/home/user/audit/d/bin1m/BTCUSDT-2026-*") if x.split("BTCUSDT-")[1][:7] >= "2026-09")
m = np.concatenate([np.load(x)[:, :5] for x in f]); m = m[np.unique(m[:, 0], return_index=True)[1]]; m = pd.DataFrame(m, columns="t o h l c".split()); m["hr"] = (m.t // 3600 * 3600).astype(int); m["r"] = np.log(m.c / m.o)
H = m.groupby("hr").agg(o=("o", "first"), c=("c", "last"), rv=("r", lambda x: 1e4 * np.sqrt((x ** 2).sum()))); H["move"] = 1e4 * np.log(H.c / H.o); H["eff"] = H.move.abs() / H.rv; H["rel"] = H.rv / H.rv.rolling(168, min_periods=100).median().shift(1)
for name, k in (("g8b's rule", dict(tops=(.95, .98, .98))), ("with 3c margin (g11)", dict(tops=(.95, .98, .98), edge=.03))):
    for lag in (1, 2):
        p = s.rule(X, W, Z, Ls, "", lag=lag, **k); fee = .05 * p.q * (1 - p.q); p["ret"] = np.where(p.won > 0, 1 - p.q - fee, -.89 * p.q - fee) / p.q; p["hr"] = p.start // 3600 * 3600; p = p.join(H, on="hr").dropna(subset=["rel"])
        print(name, "signal", lag, "s old:", len(p), f"buys {100 * p.ret.mean():+.2f}%")
        for c, q in (("rel", [0, .6, .8, 1, 1.25, 9]), ("eff", [0, .3, .7, 1.1, 1.6, 9])):
            print("   by", c, " | ".join(f"{g.left}-{g.right}: {len(v)} {100 * v.ret.mean():+.2f}% lost {100 * (v.won == 0).mean():.1f}%" for g, v in p.groupby(pd.cut(p[c], q), observed=True)))

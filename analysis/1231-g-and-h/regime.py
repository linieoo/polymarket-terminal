"""Past trades (Sep - 20 Dec): does the h rule live from straight hours and lose in calm, back-and-forth ones?  One flat bet per window at the first gap of 2c+ (h3b)."""
import numpy as np, pandas as pd, glob, sys
sys.path.insert(0, "/home/user/ad/analysis/1230-review")
from hgap import A, ok, hedged
f = sorted(x for x in glob.glob("/home/user/audit/d/bin1m/BTCUSDT-2026-*") if x.split("BTCUSDT-")[1][:7] >= "2026-07")
m = np.concatenate([np.load(x)[:, :5] for x in f]); m = m[np.unique(m[:, 0], return_index=True)[1]]; m = pd.DataFrame(m[:, :5], columns="t o h l c".split()); m["t"] = m.t.astype(int); print(len(m), "minutes", pd.to_datetime(m.t.min(), unit="s"), pd.to_datetime(m.t.max(), unit="s"))
m["hr"] = (m.t // 3600 * 3600).astype(int); m["r"] = np.log(m.c / m.o)
H = m.groupby("hr").agg(o=("o", "first"), c=("c", "last"), rv=("r", lambda x: 1e4 * np.sqrt((x ** 2).sum())), n=("t", "size")); H["move"] = 1e4 * np.log(H.c / H.o); H["eff"] = H.move.abs() / H.rv
H["base"] = H.rv.rolling(168, min_periods=100).median().shift(1); H["rel"] = H.rv / H.base  # calm or wild against the last week
for name, L in A.items():
    x = ok(L[1]).groupby("market").head(1).copy(); x["hr"] = x['T'].astype(int) - 3600; x = x.join(H, on="hr"); x["raw"] = x.ret / x.q; x["hed"] = hedged(x); x = x.dropna(subset=["rel"])
    print(name, len(x), "windows | raw %.1f%% hedged %.1f%%" % (100 * x.raw.mean(), 100 * x.hed.mean()))
    for c, q in (("rel", [0, .6, .8, 1, 1.25, 9]), ("eff", [0, .3, .7, 1.1, 1.6, 9])):
        g = x.groupby(pd.cut(x[c], q), observed=True); print("  by", {"rel": "volatility against the week's usual", "eff": "straightness"}[c], " | ".join(f"{k.left}-{k.right}: {len(v)} raw {100 * v.raw.mean():+.1f}% hedged {100 * v.hed.mean():+.1f}% (t {v.hed.mean() / v.hed.std() * len(v) ** .5:+.1f})" for k, v in g))

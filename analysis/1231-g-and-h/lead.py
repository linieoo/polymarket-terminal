"""Past hours (Sep - 20 Dec, prices real takers paid): h3b's rule by how far ahead Bitcoin was when bought, and by minutes left."""
import numpy as np, pandas as pd, glob, sys
sys.path.insert(0, "/home/user/ad/analysis/1230-review")
from hgap import A, ok, hedged
f = sorted(x for x in glob.glob("/home/user/audit/d/bin1m/BTCUSDT-2026-*") if x.split("BTCUSDT-")[1][:7] >= "2026-08"); m = np.concatenate([np.load(x)[:, :5] for x in f]); m = m[np.unique(m[:, 0], return_index=True)[1]]; m = pd.DataFrame(m, columns="t o h l c".split()); m["t"] = m.t.astype(int); m = m.set_index("t")
R = []
for name, L in A.items():
    x = ok(L[1]).groupby("market").head(1).copy(); s = x["T"].astype(int) - 3600; ts = x.ts.astype(float); ts = ts / 1000 if ts.max() > 1e11 else ts; x["at"] = m.c.reindex((ts // 60 * 60 - 60).astype(int)).values; x["o"] = m.o.reindex(s).values; x["lead"] = 1e4 * np.log(x["at"] / x.o) * np.where(x.yes.astype(bool), 1, -1); x["raw"] = x.ret / x.q; x["hed"] = hedged(x); x["set"] = name; R.append(x)
    print(name, len(x), "windows, minutes left:", x.left.describe()[["min", "50%", "max"]].round(1).tolist())
    for c, q in (("lead", [-999, 0, 5, 10, 20, 40, 999]), ("q", [.49, .55, .6, .7, .8, .9, .98])):
        print("  by", c, " | ".join(f"{k.left}-{k.right}: {len(v)} raw {100 * v.raw.mean():+.1f}% hedged {100 * v.hed.mean():+.1f}% (t {v.hed.mean() / v.hed.std() * len(v) ** .5:+.1f})" for k, v in x.groupby(pd.cut(x[c], q), observed=True)))
x = pd.concat(R); y = x[(x.q < .55)]; print("under 55c:", len(y), "| lead under 5:", len(y[y.lead < 5]), f"hedged {100 * y[y.lead < 5].hed.mean():+.1f}%", "| above:", f"{100 * y[y.lead >= 5].hed.mean():+.1f}%")

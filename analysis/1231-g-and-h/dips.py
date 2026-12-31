"""How often does h3b's rule with a flat $250 lose this much in two and a quarter days?  Past hours, Sep - 20 Dec, and its longest way back to a new high."""
import numpy as np, pandas as pd, sys
sys.path.insert(0, "/home/user/ad/analysis/1230-review")
from hgap import A, ok
x = pd.concat([ok(L[1]).groupby("market").head(1) for L in A.values()]).sort_values("T"); x["pnl"] = 250 * x.ret / x.q; s = x.set_index(pd.to_datetime(x["T"].astype(int), unit="s")).pnl
h = s.resample("1h").sum(); print(len(x), "bets", h.index[0], h.index[-1], "sum", round(x.pnl.sum()), "a day", round(x.pnl.sum() / 110))
for n in (48, 54): r = h.rolling(n).sum().dropna(); print(f"{n} hours: under -757 in {100 * (r < -757).mean():.0f}% of all stretches, under -1000 in {100 * (r < -1000).mean():.0f}%, worst {r.min():.0f}")
e = x.pnl.cumsum().values; pk = np.maximum.accumulate(e); print("deepest fall", round((pk - e).max())); d = h.groupby((h.index - pd.Timedelta(hours=5)).date).sum(); print("days up", round((d > 0).mean(), 2), "sd", round(d.std()))
f = 0; c = 0

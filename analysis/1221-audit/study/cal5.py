"""How often the leader loses at each corrected z, by time left, whole week, 5m + 15m; against normal and t5 tails."""
import numpy as np, pandas as pd
from scipy.stats import norm, t as T
R = pd.read_pickle("R.pkl"); R["a"] = R.zv.abs(); R["lost"] = ((R.zv > 0) != R.up).astype(float)
b = [0, .25, .5, .75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 3, 4, 99]
R["zb"] = pd.cut(R.a, b)
for lo, hi in ((5, 20), (20, 60), (60, 120), (120, 200), (200, 285)):
    X = R[R.left.between(lo, hi)]
    # each window weighs once per bin
    w = X.groupby(["zb", "per", "len", "start"], observed=True).lost.mean().reset_index()
    q = w.groupby(["zb", "per"], observed=True).lost.mean().unstack(); q["all"] = w.groupby("zb", observed=True).lost.mean(); q["windows"] = w.groupby("zb", observed=True).size()
    mz = X.groupby("zb", observed=True).a.mean(); q["normal"] = norm.sf(mz); q["t5"] = T.sf(mz * (5 / 3) ** .5, 5)
    print(f"--- {lo}-{hi} s left"); print((100 * q.drop(columns="windows")).round(2).assign(windows=q.windows).to_string())

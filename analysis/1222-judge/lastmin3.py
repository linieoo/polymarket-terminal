import numpy as np, pandas as pd, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import lastmin2 as L2
from lastmin2 import run, Z100, X, rule, ms100
from f4e import stats
ours = set(X.start.unique()); both = ours & set(Z100); print(len(both), "windows in both sets;", len(Z100), "his,", len(ours), "ours")
import collections
print("his windows a day:", dict(collections.Counter(pd.to_datetime(s, unit="s").strftime("%d %Hh")[:2] for s in Z100)))
for m in (.05, .08, .12):
    r = run(m, 180, 285, .5, .97); a = r[r.start.isin(both)]; b = r[~r.start.isin(both)]; x, y = rule(X[X.start.isin(both)], m, 180, 285, .5, .97)
    print(f"value>={m:.2f}\n  in both, his books: {ms100.line(a)}\n  in both, our books: same {stats(x,'ask',.05)} | next {stats(y,'nask',.05)}\n  only his (15-17 Dec): {ms100.line(b)}")
    J = a.set_index("start")[["sec", "p", "win"]].join(x.set_index("start")[["sec", "ask", "win", "pl"]], how="outer", lsuffix="_his", rsuffix="_ours"); 
    if m == .12: print(J.round(3).to_string())
for lat in (0, 100, 200, 500, 1000): print("value>=0.08, order", lat, "ms later:", ms100.line(run(.08, 180, 285, .5, .97, lat=lat)))

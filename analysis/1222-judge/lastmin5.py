"""Margin by time of the window: ours at once / next second, his 100 ms books after 200 ms; and both pooled (his windows that ours lack + ours)."""
import numpy as np, pandas as pd, io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    import lastmin4 as LM
from lastmin4 import zed, run, Z, fee, t5, F, S0, n, ms100, stats
Y = F[(F.start + 300 < S0 + n) & (F.start > S0 + 5400) & (F.sec >= 30)].copy(); Y["s"] = Y.spot_lead.where(Y.spot_lead.notna(), Y.spot); Y["z"] = zed(Y.ts.values / 1000, Y.start.values, Y.k.values, Y.s.values); up = Y.z > 0
Y["ask"] = np.where(up, Y.a1p, 1 - Y.b1p); Y["bid"] = np.where(up, Y.b1p, 1 - Y.a1p); Y["win"] = (Y.w.astype(bool) == up).astype(float); Y["pl"] = t5(np.abs(Y.z)); Y["val"] = Y.pl - Y.ask - fee(Y.ask); g = Y.groupby("start"); nu = g.z.shift(-1) > 0
Y["nask"] = np.where(nu == up, g.ask.shift(-1), 1 - g.bid.shift(-1)); Y["nval"] = Y.pl - Y.nask - fee(Y.nask); LM.X = Y; mine = set(Y.start.unique()); only = set(Z) - mine; print("tape has his t from", min(v[0].min() for v in ms100.W.values()) / 1000, "to", max(v[0].max() for v in ms100.W.values()) / 1000)
def pool(y, r):
    a = (y.win - y.nask - fee(y.nask)).dropna(); b = r.pl / r.sh; c = np.r_[a, b]; return f"{len(c):4d} buys {100*c.mean():+6.2f}c (t {c.mean()/c.std()*len(c)**.5:+.1f})" if len(c) > 5 else "-"
for lo, hi in ((30, 120), (120, 180), (180, 240), (240, 285), (120, 285)):
    for lo_v, top in ((.02, .05), (.05, .08), (.08, .12), (.12, .2), (.2, None), (.08, None), (.10, None), (.12, None)):
        x, y = LM.rule(lo_v, lo, hi, .3 if lo < 120 else .5, .97, top=top); r = run(lo_v, lo, hi, .5, .97, top=top); q = r[r.start.isin(only)] if len(r) else r
        print(f"{lo:3d}-{hi}s value {100*lo_v:2.0f}-{100*top if top else 99:2.0f}c | ours same {stats(x,'ask',.05)} | next {stats(y,'nask',.05)} | his {ms100.line(r)} | ours next + his other windows {pool(y,q)}", flush=True)

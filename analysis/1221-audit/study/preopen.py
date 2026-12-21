"""Before a window starts: P(Up) from the part of the price to beat that is already fixed. Needs no book for the calibration check."""
import numpy as np, pandas as pd
import fair01 as f1
from fair01 import *
def pre(start, t_from=-58, t_to=0, length=300):
    """tg, p_up, mean difference, sd for start+t_from .. start+t_to (seconds)"""
    tg = np.arange((start + t_from) * 1000, (start + t_to) * 1000, 100, dtype=np.int64)
    j = (tg - a0 * 1000) // 100
    if j[0] < 0 or j[-1] >= len(lead01): return None
    lead = lead01[j].astype(float); sec = tg // 1000; now = sec - s0
    ks = start - s0 - 62; clts = np.floor(g1[sec - a0, 1] / 1000).astype(np.int64) - s0
    done = np.clip(np.minimum(np.minimum(clts, now), start - s0 - 2) - ks, 0, 60)
    A = np.where(done > 0, (cs[np.clip(ks + done, 0, n)] - cs[max(ks, 0)]) / np.maximum(done, 1), 0)
    K_ = (done * A + (60 - done) * lead) / 60; rest = 60 - done
    T = start + length - 2 - tg / 1000
    w = (T - 40) + rest ** 3 / 10800 - 2 * rest ** 2 / 120
    v = v3[np.clip(sec - s0 - 2, 0, n - 1)]; sd = np.sqrt(v * lead ** 2 * np.maximum(w, 1) + .25)
    d = lead - K_
    return tg, t5(d / sd), d, sd
if __name__ == "__main__":
    rows = []
    for s in O5.index:
        o = pre(s)
        if o is None: continue
        for dt in (-40, -30, -20, -10, -5, -1):
            i = int((dt + 58) * 10); rows.append((s, dt, o[1][i], o[2][i], o[3][i], float(O5.final[s] >= O5.k[s]), O5.final[s] - O5.k[s]))
    X = pd.DataFrame(rows, columns=["s", "dt", "p", "d", "sd", "up", "fin"]).dropna(); X["per"] = np.where(X.s < 1797524000, "P0", np.where(X.s < 1797670800, "P1", "P2"))
    print("sd of standardised error", X.assign(e=(X.fin - X.d) / X.sd).groupby(["dt", "per"]).e.std().round(2).unstack().to_string())
    X["b"] = pd.cut(X.p, [0, .4, .45, .48, .52, .55, .6, 1]); print(X[X.dt.isin([-10, -1])].groupby(["dt", "b"], observed=True).agg(n=("up", "size"), said=("p", "mean"), up=("up", "mean")).round(3).to_string())
    print(X[X.dt.isin([-10, -1])].groupby(["dt", "per"]).apply(lambda q: pd.Series({"slope of up on p-.5": np.polyfit(q.p - .5, q.up - .5, 1)[0], "sd p": q.p.std()}), include_groups=False).round(2).to_string())

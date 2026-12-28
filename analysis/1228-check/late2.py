"""patience for the q bots: buy a side only once it has been cheap for M minutes (first cheap trade seen, then a cheap one again at least M minutes and at most 30 later).
Return on the money by kind; and what became of the first cheap trades, by where Kalshi stood a minute later."""
import pandas as pd, numpy as np
A = pd.read_pickle("all.pkl"); A = A[(A.c > .02) & (A.c < .97) & A.won.notna() & (A.ts < A.close) & (A.high - A.low <= .1)].copy()
def cap(y, usd=20.):
    y = y.sort_values("ts"); y = y.assign(u=y["size"] * y.c); cum = y.groupby(["slug", "l", "yes"]).u.cumsum(); y["take"] = np.clip(usd - (cum - y.u), 0, y.u); y = y[y["take"] > 0].copy(); y["pn"] = y["take"] / y.c * y.pnl; return y
def line(b, ev):
    if not len(b): return "none"
    d = b.groupby("k").pn.sum().reindex(ev).fillna(0); n = len(ev); s = b.groupby(["slug", "l", "yes"]).pn.sum()
    return f"{len(s):4d} sides, ${b['take'].sum():6.0f}, {b.pn.sum():+6.0f} ({100 * b.pn.sum() / b['take'].sum():+4.0f}%), t {d.mean() / max(d.std(), 1e-9) * n ** .5:+.1f}, won {100 * (s > 0).mean():.0f}%"
for g in ("rain", "gas", "ships", "shippeak", "rotten"):
    B = A[A.g == g]; ev = B.k.unique(); print("===", g, len(ev), "events")
    for E in (.04, .02):
        x = B[B.e >= E].sort_values("ts"); first = x.groupby(["slug", "l", "yes"]).ts.transform("first"); print(f" from {100 * E:.0f}c  at once      {line(cap(x), ev)}")
        for m in (.33, 1, 2, 5, 15): print(f"           {m:5.2f} min on {line(cap(x[x.ts >= first + 60 * m]), ev)}")
        # patient run: cheap trades of the side inside one run (no expensive trade between), at least M minutes after its start
        y = B.sort_values("ts").copy(); y["ok"] = y.e >= E; y["run"] = y.groupby(["slug", "l", "yes"]).ok.transform(lambda s: (~s).cumsum()); z = y[y.ok].copy(); st = z.groupby(["slug", "l", "yes", "run"]).ts.transform("first")
        for m in (1, 2, 5): print(f"   same run {m:5.2f} min on {line(cap(z[z.ts >= st + 60 * m]), ev)}")

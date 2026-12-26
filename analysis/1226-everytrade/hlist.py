"""Every window of one fast bot, one line each.  python hlist.py OUTDIR BOT [all]"""
import sys, re, time, io, glob, numpy as np, pandas as pd, zstandard
O, bot = sys.argv[1:3]
B = pd.read_pickle(O + "/buys.pkl"); P = pd.read_pickle(O + "/pos.pkl")
b = B[(B.svc == "fast") & (B.bot == bot)].copy(); p = P[(P.svc == "fast") & (P.bot == bot)]
k = p.set_index(["run", "asset"])[["win", "slug", "yes", "pnl", "open"]]
b = b.join(k, on=["run", "asset"], rsuffix="_p"); b["slug"] = b.slug.fillna(b.slug_p)
m = b.slug.str.extract(r"-(\d+)([mh])-(\d{10})$"); b["dur"] = m[0].astype(float) * np.where(m[1] == "m", 60, 3600); b["start"] = m[2].astype(float); b["end"] = b.start + b.dur
b["left"] = b.end - b.ts / 1000
hm = lambda t: time.strftime("%a %d %H:%M", time.gmtime(t - 5 * 3600))
for (run, slug), g in b.groupby(["run", "slug"], sort=False):
    sides = g.groupby("asset"); s = []
    for a, x in sides:
        s.append(f"{'Up' if x.yes.iloc[0] else 'Down':4s} {x.sh.sum():6.0f} at {100*(x.px*x.sh).sum()/x.sh.sum():5.1f}c fair {100*(x.fair.astype(float)).mean():5.1f}c z {x.z.astype(float).mean():+.2f} left {x.left.iloc[0]/60:5.1f}m won {x.win.iloc[0]}")
    pn = sum(p[(p.run == run) & (p.asset == a)].pnl.sum() for a, _ in sides)
    print(f"{hm(g.ts.iloc[0]/1000)} {slug[-22:]:22s} {pn:+8.1f} | " + " || ".join(s))

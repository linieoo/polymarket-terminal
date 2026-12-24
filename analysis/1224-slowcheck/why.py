"""Why do the sides that are behind lose? Two causes to tell apart, on every window of the tape, looked at once a minute:
  size of the moves: (remaining move / the move our price expects)^2, 1 = our volatility is right, below 1 = we expect too much
  direction: remaining move in the direction of the side that is ahead, in expected moves (0 = none, above 0 = the coin runs on)
why.py FOLDER PATTERN [from MMDDHH] [to MMDDHH]"""
import sys, json, collections
import numpy as np, pandas as pd
from scipy.stats import norm
sys.argv, args = sys.argv[:1] + sys.argv[1:], sys.argv[1:]
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open("/home/user/slowcheck/vol.py").read().split("D[\"m\"] =")[0])
I = json.load(open("/home/user/slowcheck/info.json"))
D["K"] = [I.get(s, [None])[0] for s in D.slug]; D["hi"] = [I.get(s, [None, None])[1] for s in D.slug]
D = D[D.K.notna() & D.hi.isna() & (D.left > 2) & D.S.notna() & D.Send.notna()].copy()
D["K"] = D.K.astype(float); D["d"] = norm.ppf(D.f.clip(.002, .998)); D["x"] = np.log(D.S / D.K)
D = D[(abs(D.d) > .15) & (np.sign(D.d) == np.sign(D.x)) & (abs(D.x) > 5e-5)]
D["sd"] = D.x / D.d; D = D[(D.sd > 0) & np.isfinite(D.sd)]
D["r"] = np.log(D.Send / D.S) / D.sd; D["run"] = D.r * np.sign(D.x)
D["day"] = pd.to_datetime(D["T"], unit="s").dt.strftime("%d")
def cl(x, g):
    m = x.mean(); u = pd.Series(np.asarray(x - m)).groupby(np.asarray(g)).sum(); return m, np.sqrt((u ** 2).sum()) / len(x)
print(len(D), "looks,", D.slug.nunique(), "markets")
for by in (["kind"], ["kind", "day"], ["kind", "coin"]):
    for g, h in D.groupby(by):
        if h["T"].nunique() < 6: continue
        v, sv = cl(np.minimum(h.r ** 2, 25), h["T"]); m, sm = cl(h.run.clip(-5, 5), h["T"])
        print(f"  {' '.join(g):12s} {h.slug.nunique():4d} markets {h['T'].nunique():3d} ends: moves^2 against expected {v:.2f} (+-{sv:.2f}) = {100*np.sqrt(v)-100:+.0f}% in size | runs on {m:+.2f} (+-{sm:.2f})")

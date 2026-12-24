"""Expected size of the coin's moves: ours, the market's (from the middle of the book) and what really came, by day and kind."""
import json, numpy as np, pandas as pd
from scipy.stats import norm
D = pd.concat([pd.read_pickle("/home/user/slowcheck/minutes.pkl")]); I = json.load(open("/home/user/slowcheck/info.json"))
D["K"] = [I.get(s, [None])[0] for s in D.slug]; D["hi"] = [I.get(s, [None, None])[1] for s in D.slug]
D = D[D.K.notna() & D.hi.isna() & (D.left > 3)].copy(); D["K"] = D.K.astype(float)
D["m"] = np.where(D.ask - D.bid <= .06, (D.ask + D.bid) / 2, np.nan); D = D[np.isfinite(D.m) & D.S.notna() & D.Send.notna()]
D["x"] = np.log(D.S / D.K)
for n, c in (("our", "f"), ("mkt", "m")):
    d = norm.ppf(D[c].clip(.002, .998)); D[n] = np.where((abs(d) > .15) & (np.sign(d) == np.sign(D.x)), D.x / d, np.nan)
D = D[D.our.notna() & D.mkt.notna() & (abs(D.x) > 1e-4)]; D["r2"] = np.log(D.Send / D.S) ** 2
D["day"] = pd.to_datetime(D["T"], unit="s").dt.strftime("%d"); h = D.left * 60
D["part"] = np.where(D["T"] < pd.Timestamp("2026-12-23 10:00", tz="UTC").timestamp(), "until 23 Dec 5 AM NY", "since")
for (kd, p), g in D.groupby(["kind", "part"]):
    if g["T"].nunique() < 8: continue
    # one weight per look, moves in units of our expectation
    u = g.r2 / g.our ** 2; w = g.r2 / g.mkt ** 2; ratio = np.exp(np.median(np.log(g.mkt / g.our)))
    se = lambda x: np.sqrt((pd.Series(np.asarray(x - x.mean())).groupby(g["T"].values).sum() ** 2).sum()) / len(x)
    print(f"{kd:8s} {p:22s} {g.slug.nunique():4d} markets | the market expects {100*ratio-100:+5.1f}% against ours | really came: {100*np.sqrt(u.clip(0,25).mean())-100:+5.1f}% against ours ({u.clip(0,25).mean():.2f}+-{se(u.clip(0,25)):.2f}), {100*np.sqrt(w.clip(0,25).mean())-100:+5.1f}% against the market's ({w.clip(0,25).mean():.2f}+-{se(w.clip(0,25)):.2f})")

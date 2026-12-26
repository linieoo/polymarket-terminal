"""What a share was worth after a slow bot had sold it early: middle of the book 5, 15, 30 minutes later and the end, against what the sale brought (cents; the coin's own move taken out in f..).  python sales.py"""
import numpy as np, pandas as pd
P = pd.read_pickle("newout/pos.pkl"); R = pd.read_pickle("newout/slowtape.pkl"); res = pd.read_pickle("newout/res.pkl")
s = P[P.svc.isin(["slow", "far"]) & (P.ns == 1) & ~P.open & P.t1.notna()].copy(); s["px"] = (s.got - s.sfee.fillna(0)) / s.sold if "sfee" in s else s.got / s.sold; s["T"] = s.t1 / 1000
out = []
for slug, g in s.groupby("slug"):
    if slug not in R: continue
    t, S, f, b, bu, a, au, h = R[slug].T; mid = (a + b) / 2; y = res.get(slug, np.nan)
    for x in g.itertuples():
        i = np.searchsorted(t, x.T) - 1
        if i < 0 or x.T - t[i] > 45: continue
        sg = 1 if x.yes else -1; r = [x.bot, x.kind, x.coin, x.T, x.px, sg * mid[i] + (0 if x.yes else 1)]
        for m in (5, 15, 30):
            j = np.searchsorted(t, x.T + 60 * m)
            v = np.nan if j >= len(t) or t[j] - x.T - 60 * m > 45 else (mid[j] if x.yes else 1 - mid[j])
            r += [100 * (v - x.px), 100 * (v - x.px - sg * (h[j] - h[i])) if v == v else np.nan]
        w = y if x.yes else 1 - y; r += [100 * (w - x.px), 100 * (w - x.px - sg * (h[-1] - h[i]))]; out.append(r)
E = pd.DataFrame(out, columns="bot kind coin T px mid0 m5 f5 m15 f15 m30 f30 end fend".split()); E.to_pickle("newout/sales.pkl")
E["hr"] = (E["T"] // 3600).astype(int); E["day"] = pd.to_datetime((E["T"] - 5 * 3600) // 86400 * 86400, unit="s").dt.strftime("%a %d")
def st(x, c):
    z = x[["hr", "kind", "coin", c]].dropna()  # one hour is one bet: the bots sell the same shares
    if len(z) < 5: return "      -"
    g = z.groupby("hr")[c].mean(); return f"{g.mean():+5.1f} (t {g.mean() / g.std() * np.sqrt(len(g)):+4.1f})"
print(len(E), "early sales; what the share was worth later, cents over what the sale brought (hours counted once)")
for name, x in [("all", E)] + list(E.groupby("kind")) + [("ahead 50c+", E[E.px >= .5]), ("behind", E[E.px < .5])] + list(E.groupby("day")) + [(b, E[E.bot == b]) for b in ("v9", "v15b", "v17", "v28", "v30", "v31", "v32", "v6", "v8w")]:
    print(f"{name:12s} {len(x):5d}", *[f"{c}: {st(x, c)}" for c in ("m5", "f5", "m15", "f15", "m30", "f30", "end", "fend")])

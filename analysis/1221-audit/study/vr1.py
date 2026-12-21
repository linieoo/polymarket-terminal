import pandas as pd, numpy as np
F = pd.read_pickle("F1.pkl")
G = F[F.spot_src == "chainlink"].copy()
G["sec"] = ((G.ts - G.spot_age_ms) // 1000).astype(int)  # the second chainlink observed it
t = G.drop_duplicates("sec", keep="last").set_index("sec").spot.sort_index()
s = t.reindex(range(t.index.min(), t.index.max() + 1))
print("seconds", len(s), "missing", s.isna().mean())
s = s.ffill(limit=5)
ls = np.log(s)
seg = ls.values
def vr(mask=None):
    out = {}
    r1 = np.diff(seg); 
    for k in (1, 2, 3, 5, 10, 15, 30, 60, 120, 300):
        d = seg[k:] - seg[:-k]
        if mask is not None: d = d[mask[:len(d)]]
        out[k] = np.nanmean(d ** 2) / k
    return {k: v / out[1] for k, v in out.items()}, np.sqrt(out[1])
print("all", {k: round(v, 2) for k, v in vr()[0].items()})
# by current vol regime (trailing 300 s rv at 1 s)
r1 = np.concatenate([[np.nan], np.diff(seg)]) ** 2
rv300 = pd.Series(r1).rolling(300, min_periods=200).mean().values
q = np.nanquantile(rv300, [0, .2, .4, .6, .8, 1])
for a, b in zip(q[:-1], q[1:]):
    m = (rv300 >= a) & (rv300 < b)
    o, s1 = vr(m)
    fut = {k: np.sqrt(np.nanmean(((seg[k:] - seg[:-k]) ** 2)[m[:len(seg) - k]]) / k) for k in (30, 60, 150, 300)}
    print(f"s300 {np.sqrt(a):.1e}-{np.sqrt(b):.1e}: future per-sqrt-second vol / current s300:", {k: round(v / np.sqrt(np.nanmean(rv300[m])), 2) for k, v in fut.items()})
# autocorrelation of 1 s returns
r = np.diff(seg); r = r[~np.isnan(r)]
print("acf", [round(np.corrcoef(r[:-k], r[k:])[0, 1], 3) for k in (1, 2, 3, 4, 5, 10)])

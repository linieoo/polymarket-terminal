"""All per-second rows of a1 (5m) since 17 Dec with the corrected model: mean from the nowcast, 3-term volatility, t5 tails."""
import glob, numpy as np, pandas as pd, os
from pxlib import zread, D as DD
xs = []
for p in sorted(glob.glob(f"{DD}/audit2/feat-*.csv.zst")):
    try: d = zread(p, low_memory=False)
    except Exception as e: print("skip", p, e); continue
    d["run"] = os.path.basename(p)[5:-8]; xs.append(d)
F = pd.concat(xs, ignore_index=True)
print("rows", len(F), F.series.value_counts().to_dict())
F.to_pickle("Fall.pkl")
F5 = F[F.series == "5m"].copy()
off = pd.read_pickle("off.pkl"); off["start"] = off.index.str.rsplit("-", n=1).str[1].astype(int)
o5 = off[off.index.str.contains("-5m-")].set_index("start")
F5["K"] = F5.start.map(o5.k); F5["final"] = F5.start.map(o5.final)
F5 = F5.dropna(subset=["K", "final"])
F5["up"] = (F5.final >= F5.K).astype(int)
Z = np.load("px.npz"); s0 = int(Z["s0"]); x = Z["tape"]; a = int(Z["a"]) // 1000; g = Z["g1"]; lead01 = Z["lead01"]; cl01 = Z["cl01"]
n = len(x); lx = np.log(x); cs = np.concatenate([[0], np.nancumsum(x)])
def rv(k, w):
    d = np.full(n, np.nan); d[k:] = (lx[k:] - lx[:-k]) ** 2 / k
    return pd.Series(d).rolling(w, min_periods=int(w * .3)).mean().ffill(limit=30).values
r60, r300, r5400 = rv(1, 60), rv(10, 300), rv(10, 5400)
v3 = np.exp(-3.22 + .24 * np.log(r60) + .30 * np.log(r300) + .26 * np.log(r5400))
i = np.clip(F5.ts.values // 1000 - s0 - 2, 0, n - 1)
F5["v3"] = v3[i]
j = np.clip(((F5.ts.values / 1000 - a) * 10).astype(int), 0, len(lead01) - 1)
F5["lead"] = lead01[j]; F5["cl"] = cl01[j]
E = F5.start.values + 300 - s0; now = F5.ts.values // 1000 - s0
clts = np.floor(g[np.clip(F5.ts.values // 1000 - a, 0, len(g) - 1), 1] / 1000).astype(int) - s0
st = E - 62; done = np.clip(np.minimum(np.minimum(clts + 1, now), E - 2) - st, 0, 60)
A = np.where(done > 0, (cs[np.clip(st + done, 0, n)] - cs[np.clip(st, 0, n)]) / np.maximum(done, 1), 0)
F5["m2"] = (done * A + (60 - done) * F5.lead) / 60
r = F5.secs_left.values - 2; rest = 60 - done
F5["w"] = np.where(r > 60, r - 40, rest ** 3 / 10800)
F5["sdv"] = np.sqrt(F5.v3 * F5.m2 ** 2 * F5.w + .25)
def t5(z):
    t = z * np.sqrt(5 / 3); th = np.arctan(t / np.sqrt(5)); return .5 + (th + np.sin(th) * np.cos(th) * (1 + 2 / 3 * np.cos(th) ** 2)) / np.pi
F5["zv"] = (F5.m2 - F5.K) / F5.sdv; F5["pv"] = t5(F5.zv)
F5["mid"] = np.where((F5.a1p - F5.b1p) <= .0501, (F5.a1p + F5.b1p) / 2, np.nan)
F5["per"] = np.where(F5.ts < 1797670800e3, "P1", "P2")
F5 = F5.sort_values("ts").drop_duplicates(["start", "ts"])
F5.to_pickle("F5.pkl")
print("5m rows", len(F5), "windows", F5.start.nunique(), F5.groupby("per").start.nunique().to_dict(), "nan pv", F5.pv.isna().mean().round(4), "nan mid", F5.mid.isna().mean().round(3))

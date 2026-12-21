"""Lock/late bots under the old and the corrected model: first moment a window qualifies; both periods. Fill = displayed ask; and ask 1 s later (cap +1c)."""
import numpy as np, pandas as pd
F = pd.read_pickle("F5.pkl").sort_values(["start", "ts"]).reset_index(drop=True)
F["sec"] = (F.ts // 1000).astype(int); F = F.drop_duplicates(["start", "sec"], keep="last").reset_index(drop=True)
F["da"] = 1 - F.b1p; F["z1"] = (F["mean"] - F.k) / F.sd; F["zv"] = (F.m2 - F.K) / F.sdv
g = F.groupby("start"); s = g["sec"].shift(-1) - F.sec == 1
F["ua1"] = g.a1p.shift(-1).where(s); F["da1"] = g.da.shift(-1).where(s)
F["d2"] = (F.m2 - F.K).abs()
def run(zc, zmin, zmax=99, lo=.90, hi=.99, smin=20, smax=120, dmin=0, extra=None):
    z = F[zc].values; up = z > 0; a = np.where(up, F.a1p, F.da); a1 = np.where(up, F.ua1, F.da1)
    ok = (np.abs(z) >= zmin) & (np.abs(z) < zmax) & (a >= lo) & (a <= hi) & F.secs_left.between(smin, smax) & ((F.lead > F.K) == up) & (F.d2 >= dmin) & (F.book_age_ms.fillna(9e9) < 2000)
    if extra is not None: ok &= extra
    X = F[ok].assign(up_=up[ok], a=a[ok], a1=a1[ok]).drop_duplicates("start")
    out = []
    for per in ("P1", "P2", "all"):
        Y = X if per == "all" else X[X.per == per]
        if len(Y) < 5: out.append(f"{per} n {len(Y)}"); continue
        won = (Y.up == 1) == Y.up_; r = won / Y.a - 1 - .05 * (1 - Y.a)
        out.append(f"{per} n {len(Y):3d} lost {int((~won).sum()):2d} ask {Y.a.mean():.4f} ret {100 * r.mean():+.2f}% t {r.mean() / max(r.std(), 1e-9) * len(Y) ** .5:+.1f}")
    return " | ".join(out)
print("asks .90-.99, 20-120 s left")
for zc, zs in (("z1", (2.5, 3, 3.5, 4)), ("zv", (1.25, 1.5, 1.75, 2, 2.25, 2.5))):
    for zm in zs: print(f"  {zc} >= {zm}:", run(zc, zm))
print("asks .80-.95")
for zc, zs in (("z1", (1.5, 2, 2.5, 3)), ("zv", (.75, 1, 1.25, 1.5, 1.75))):
    for zm in zs: print(f"  {zc} >= {zm}:", run(zc, zm, lo=.8, hi=.95))
print("asks .95-.99")
for zm in (1.5, 1.75, 2, 2.25): print(f"  zv >= {zm}:", run("zv", zm, lo=.95, hi=.995))
print("asks .97-.999, 10-120 s")
for zm in (1.5, 2, 2.5, 3): print(f"  zv >= {zm}:", run("zv", zm, lo=.97, hi=.9991, smin=10))
print("wider time 20-240, .90-.99")
for zm in (1.5, 1.75, 2, 2.25, 2.5): print(f"  zv >= {zm}:", run("zv", zm, smax=240))
# calibration of the corrected model and of the market among favourites
X = F[F.secs_left.between(20, 240) & F.mid.notna()].copy(); fav = X.mid > .5
X["m_"] = np.where(fav, X.mid, 1 - X.mid); X["p_"] = np.where(fav, X.pv, 1 - X.pv); X["w_"] = np.where(fav, X.up, 1 - X.up)
for c in ("m_", "p_"):
    b = pd.cut(X[c], [.5, .6, .7, .8, .85, .9, .93, .96, .98, .99, 1]); 
    q = X.groupby([b, "per"], observed=True).agg(n=("w_", "size"), wins=("start", "nunique"), said=(c, "mean"), won=("w_", "mean")).round(3).unstack(); print({"m_": "MARKET", "p_": "CORRECTED MODEL"}[c], "favourite's price against how often it won"); print(q.to_string())

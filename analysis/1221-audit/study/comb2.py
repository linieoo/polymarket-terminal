"""Do the combined forecast's last-2-minute edges survive a 1-2 s delay?"""
import numpy as np, pandas as pd
F = pd.read_pickle("Fp.pkl").sort_values(["start", "ts"]).reset_index(drop=True)
fee = lambda a: .05 * a * (1 - a); g = F.groupby("start")
for d in (1, 2):
    s = g["sec"].shift(-d) - F.sec == d
    F[f"ua{d}"] = g.a1p.shift(-d).where(s); F[f"da{d}"] = (1 - g.b1p.shift(-d)).where(s)
def rep(Y, a):
    out = []
    for per in ("P1", "P2"):
        m = (Y.per == per).values & ~np.isnan(a)
        if m.sum() < 6: out.append(f"{per} n {m.sum()}"); continue
        won = np.where(Y.side, Y.up, 1 - Y.up)[m]; r = won / a[m] - 1 - .05 * (1 - a[m]); c = won - a[m] - fee(a[m])
        out.append(f"{per} n {m.sum():3d} ask {a[m].mean():.3f} won {won.mean():.3f} ret {100 * r.mean():+.1f}% t {r.mean() / r.std() * m.sum() ** .5:+.1f} c/share {100 * c.mean():+.1f}")
    return " | ".join(out)
for col in ("pl", "pg"):
    p = F[col]; eu = p - F.a1p - fee(F.a1p); ed = 1 - p - F.da - fee(F.da); side = (eu >= ed).values; ed_ = np.where(side, eu, ed); a = np.where(side, F.a1p, F.da)
    print("==", col)
    for tlo, thi in ((10, 60), (60, 120), (10, 120)):
        for lo, hi in ((.05, .5), (.5, .8), (.8, .97), (.05, .97)):
            thr = .02
            ok = (ed_ >= thr) & F.secs_left.between(tlo, thi).values & (a > lo) & (a <= hi)
            X = F[ok].assign(side=side[ok], a=a[ok]).drop_duplicates("start")
            a1 = np.where(X.side, X.ua1, X.da1).astype(float); a2 = np.where(X.side, X.ua2, X.da2).astype(float)
            c1 = np.where(a1 <= X.a + .011, a1, np.nan)
            print(f"  {tlo}-{thi} s ask {lo}-{hi}\n      seen    {rep(X, X.a.values)}\n      +1 s    {rep(X, a1)}\n      +1 s,<=+1c {rep(X, c1)}")

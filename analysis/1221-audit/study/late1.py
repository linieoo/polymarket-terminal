"""Last minute: buy at the displayed ask where the corrected model sees an edge; one buy a window; by period."""
import numpy as np, pandas as pd
F = pd.read_pickle("F5.pkl").sort_values("ts")
fee = lambda a: .05 * a * (1 - a)
F["da"] = 1 - F.b1p; F["dsz"] = F.b1s
def sim(p, tmin, tmax, thr, lo, hi, X=F, per=None, one=True, maxage=2000):
    eu = p - X.a1p - fee(X.a1p); ed = (1 - p) - X.da - fee(X.da)
    side = eu.fillna(-9) >= ed.fillna(-9); ed_ = np.where(side, eu, ed); a = np.where(side, X.a1p, X.da); sz = np.where(side, X.a1s, X.dsz)
    ok = (ed_ >= thr) & (a >= lo) & (a <= hi) & (X.secs_left >= tmin) & (X.secs_left <= tmax) & (X.book_age_ms.fillna(9e9) <= maxage)
    Y = X[ok].assign(side=side[ok], a=a[ok], sz=sz[ok], ed=ed_[ok])
    if one: Y = Y.drop_duplicates("start")
    won = np.where(Y.side, Y.up, 1 - Y.up); Y["r"] = won / Y.a - 1 - .05 * (1 - Y.a); Y["won"] = won
    out = []
    for per in ("P1", "P2"):
        Z = Y[Y.per == per]
        out.append(f"{per}: n {len(Z):3d} won {Z.won.mean():.3f} ask {Z.a.mean():.3f} ret {Z.r.mean():+.3f} t {Z.r.mean() / max(Z.r.std(), 1e-9) * max(len(Z), 1) ** .5:+.2f}" if len(Z) > 3 else f"{per}: n {len(Z)}")
    return " | ".join(out)
for nm in ("pv", "p_model"):
    print("==", nm)
    for tmin, tmax in ((3, 10), (5, 20), (10, 30), (20, 60), (60, 120), (120, 300)):
        for thr in (.02, .05, .1, .2):
            print(f"{tmin:3d}-{tmax:3d} s, edge {thr:.2f}:", sim(F[nm], tmin, tmax, thr, .03, .98))

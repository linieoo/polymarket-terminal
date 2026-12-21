"""Are the corrected model's big edges tradable? Fill at the ask 1, 2, 3 s later (limit = model price then), by period."""
import numpy as np, pandas as pd
F = pd.read_pickle("F5.pkl").sort_values(["start", "ts"]).reset_index(drop=True)
fee = lambda a: .05 * a * (1 - a)
F["da"] = 1 - F.b1p; F["sec"] = (F.ts // 1000).astype(int); F["dsz"] = F.b1s
F = F.drop_duplicates(["start", "sec"], keep="last").reset_index(drop=True)
g = F.groupby("start")
for d in (1, 2, 3, 5):
    s = g["sec"].shift(-d) - F.sec == d
    for c in ("a1p", "da", "pv", "mid"): F[f"{c}_{d}"] = g[c].shift(-d).where(s)
def picks(pcol, tmin, tmax, thr, lo=.03, hi=.98, extra=None):
    p = F[pcol]; eu = p - F.a1p - fee(F.a1p); ed = (1 - p) - F.da - fee(F.da)
    side = eu.fillna(-9) >= ed.fillna(-9); e = np.where(side, eu, ed); a = np.where(side, F.a1p, F.da)
    ok = (e >= thr) & (a >= lo) & (a <= hi) & F.secs_left.between(tmin, tmax) & (F.book_age_ms.fillna(9e9) <= 2000)
    if extra is not None: ok &= extra
    return F[ok].assign(side=side[ok], a=a[ok], e=e[ok])
def score(Y, a):
    won = np.where(Y.side, Y.up, 1 - Y.up); r = won / a - 1 - .05 * (1 - a); return r, won
def line(Y, a, nm):
    r, won = score(Y, a); out = []
    for per in ("P1", "P2"):
        m = (Y.per == per).values & ~np.isnan(a); q = r[m]
        out.append(f"{per}: n {m.sum():3d} won {won[m].mean():.3f} at {a[m].mean():.3f} ret {q.mean():+.3f} t {q.mean() / max(q.std(), 1e-9) * m.sum() ** .5:+.2f}" if m.sum() > 3 else f"{per} n {m.sum()}")
    return f"   {nm:28s}" + " | ".join(out)
for tmin, tmax, thr in ((20, 60, .1), (20, 60, .2), (60, 120, .1), (120, 300, .05), (120, 300, .08), (120, 300, .1), (120, 300, .15), (20, 300, .1), (20, 300, .15)):
    Y = picks("pv", tmin, tmax, thr).drop_duplicates("start")
    print(f"--- {tmin}-{tmax} s, edge >= {thr}: book age ms med {Y.book_age_ms.median():.0f}, |lead-cl| med ${(Y.lead - Y.cl).abs().median():.1f}, spread {100 * (Y.a1p - Y.b1p).mean():.1f}c, mid NaN {Y.mid.isna().mean():.2f}")
    print(line(Y, Y.a.values, "at the ask seen"))
    for d in (1, 2, 5):
        ad = np.where(Y.side, Y[f"a1p_{d}"], Y[f"da_{d}"]).astype(float)
        print(line(Y, ad, f"at the ask {d} s later"))
        cap = np.where(ad <= Y.a.values + .02, ad, np.nan); print(line(Y, cap, f"  only if <= seen + 2c, {d} s"))

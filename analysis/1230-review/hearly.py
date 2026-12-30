"""h11: thin gaps only from 40 minutes before the end on, wide ones also earlier?  Growing bet (quarter Kelly, same side, $20 additions); past trades and our recorded books."""
import numpy as np, pandas as pd, multiprocessing as mp
from hgap import A, ok
from hsize3 import topup, kelly
import hsim
R = {"2c+ from 50 min (h10)": (.02, 50, .02), "2c+ from 45": (.02, 45, .02), "2c+ from 40": (.02, 40, .02), "2c+ from 35": (.02, 35, .02), "2c+ from 40, 4c+ from 50": (.02, 40, .04), "2c+ from 40, 5c+ from 50": (.02, 40, .05), "2c+ from 40, 7c+ from 50": (.02, 40, .07), "2c+ from 35, 5c+ from 50": (.02, 35, .05), "3c+ from 40, 5c+ from 50": (.03, 40, .05), "3c+ from 40": (.03, 40, .03 + 9)}
def past(n):
    m, l1, e = R[n]; out = []
    for L in A.values():
        for age in (1, 3):
            X = ok(L[age], l0=4, l1=50, m=m); X = X[(X.left <= l1) | (X.edge >= e) & (e > m)] if e != m else X[X.left <= l1]; x, u = topup(X, kelly(.25)); d = (x["T"] // 86400).astype(int); al = range(int(L[1]["T"].min() // 86400), int(L[1]["T"].max() // 86400) + 1)
            h = ((x.ret - .91 * (x.ret - x.hret)) / x.q * u).groupby(d).sum().reindex(al, fill_value=0.); r = (x.ret / x.q * u).groupby(d).sum().reindex(al, fill_value=0.); out.append(f"{100 * h.sum() / u.sum():+.1f}% ${h.mean():+4.0f}/day t {h.mean() / h.std() * len(h) ** .5:+.1f} (raw ${r.mean():+4.0f})")
    return " | ".join(out)
def books(n):
    m, l1, e = R[n]; late = lambda left, gap: left <= l1 or (e > m and gap >= e); W, b = hsim.run(m=m, l0=4, l1=50, stake=lambda win, ask, owns, spent: x if (x := min(250., .25 * hsim.kelly(win, ask) * owns) - spent) >= (20 if spent else 5 * ask) else 0., same=True, late=late)
    h, w = W.groupby("start").hpnl.sum(), W.groupby("start").pnl.sum(); eq = np.r_[0, np.cumsum(w.values)]; return f"{len(w)} windows ${W.usd.sum() / len(w):.0f}, hedged {100 * h.sum() / W.usd.sum():+.1f}% ${h.sum():+.0f} t {h.mean() / h.std() * len(h) ** .5:+.1f}, raw ${w.sum():+.0f}, fall ${(np.maximum.accumulate(eq) - eq).max():.0f}"
if __name__ == "__main__":
    with mp.Pool(4) as p: a, b = p.map_async(past, R), p.map_async(books, R); a, b = a.get(), b.get()
    print("past: Sep-17 Nov, price 1 s old | 3 s old | 18 Nov-20 Dec, 1 s | 3 s || our books 22-30 Dec")
    for n, x, y in zip(R, a, b): print(f"{n:27} {x} || {y}")

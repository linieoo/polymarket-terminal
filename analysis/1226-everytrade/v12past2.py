import sys, os; os.chdir("/home/user/audit/slow"); sys.path[:0] = ["/home/user/ad/analysis/1221-night/slow", "/home/user/audit/slow", "/home/user/audit/hr"]
import numpy as np, pandas as pd, noonseq as N, time
from concurrent.futures import ProcessPoolExecutor
A = N.load("B12j.pkl"); CUT = 1795237200  # 21 Nov: fee 1% from then on
def job(a):
    nm, kw = a; R, n, usd, held = N.run(A, **kw); o = []
    for x in (R[R.index < CUT], R[R.index >= CUT]):
        d = len(x); free = x.raw - .9 * x.h; o.append(f"raw {x.raw.mean():+6.1f} sd {x.raw.std():4.0f} up {(x.raw > 0).mean():4.0%} worst {x.raw.min():6.0f} | without direction {free.mean():+6.1f} t {free.mean() / free.std() * d ** .5:+4.1f}")
    return f"{nm:34} {(n[0] + n[1]) / len(R):4.1f} fills ${(usd[0] + usd[1]) / len(R):4.0f}/day | Nov 1-20: {o[0]} || Nov 21-Dec 20: {o[1]}"
base = dict(m_buy=9, y_take=9, usd=50, side_cap=10, cap=250, day_cap=1000, gap_bid=60, m_bid=.05, y_lim=.02)
J = [("v12b as it runs", {})]
for m in (.05, .06, .07, .08):
    for take in (9, 0):
        for sc, dc, ex in ((10, 1000, 250), (3, 500, 120), (2, 400, 80), (1, 300, 80)):
            J.append((f"{100 * m:.0f}c {'sells at fair' if take == 0 else 'limit only  '} side {sc} noon {dc} exp {ex}", dict(m_bid=m, y_take=take, side_cap=sc, day_cap=dc, cap=ex)))
if __name__ == "__main__":
    t0 = time.time()
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job, [(n, {**base, **k}) for n, k in J]): print(r)
    print(round(time.time() - t0, 1), "s")

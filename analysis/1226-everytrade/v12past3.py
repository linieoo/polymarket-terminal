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
c = dict(m_bid=.06, y_take=0, side_cap=2, day_cap=400, cap=80)
J = [("v12b as it runs", {}), ("A: 6c, sells at fair, 2 a side, $400", c), ("v16b (1 a side, buys 4c, bids 5c)", dict(m_buy=.04, m_bid=.05, y_take=0, side_cap=1, day_cap=1000, cap=250, nbuy=5))]
for mb in (.04, .05, .06, .08): J.append((f"A + buys at {100 * mb:.0f}c", {**c, "m_buy": mb, "nbuy": 5}))
for u, dc, ex in ((30, 300, 60), (40, 400, 80), (75, 500, 120), (100, 700, 160)): J.append((f"A with ${u}, noon {dc}", {**c, "usd": u, "day_cap": dc, "cap": ex}))
for lo in (15, 30, 60, 120): J.append((f"A until {lo} min before noon", {**c, "lo": lo}))
for yt in (.0, -.01, .01, .02): J.append((f"A sells from {100 * yt:+.0f}c", {**c, "y_take": yt}))
for yl in (.01, .03, .05): J.append((f"A limit sale {100 * yl:+.0f}c", {**c, "y_lim": yl}))
for ex in (30, 50, 120, 200): J.append((f"A exposure {ex}", {**c, "cap": ex}))
for b0 in (.1, .2, .3): J.append((f"A from {100 * b0:.0f}c", {**c, "b0": b0}))
if __name__ == "__main__":
    t0 = time.time()
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job, [(n, {**base, **k}) for n, k in J]): print(r)
    print(round(time.time() - t0, 1), "s")

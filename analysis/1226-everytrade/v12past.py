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
J = [("v12b as it runs (0.17-12 h, 5c)", {})] + [(f"hours {a / 60:g}-{b / 60:g}", dict(lo=a, hi=b)) for a, b in ((15, 60), (15, 180), (60, 180), (180, 360), (360, 720), (180, 720), (120, 720), (360, 540), (540, 720))]
J += [(f"margin {m}c", dict(m_bid=m / 100)) for m in (3, 4, 6, 7, 8, 10)] + [(f"margin {m}c, 3-12 h", dict(m_bid=m / 100, lo=180)) for m in (3, 4, 6, 8)] + [("one order a side", dict(side_cap=1)), ("two orders a side", dict(side_cap=2)), ("one a side, 3-12 h", dict(side_cap=1, lo=180)), ("held to the end", dict(y_lim=9)), ("held, 3-12 h", dict(y_lim=9, lo=180)), ("sold 4c over", dict(y_lim=.04)), ("sold 0c over", dict(y_lim=0)), ("sold 4c over, 3-12 h", dict(y_lim=.04, lo=180)), ("+ sells into bids at fair", dict(y_take=0)), ("+ sells into bids at fair, 3-12 h", dict(y_take=0, lo=180)), ("$50, exposure 80", dict(cap=80)), ("exposure 80, 3-12 h", dict(cap=80, lo=180)), ("exposure 40", dict(cap=40)), ("price 20-93c", dict(b0=.2)), ("price 50-93c", dict(b0=.5)), ("price 5-50c", dict(b1=.5)), ("btc only", dict(coins=("btc",))), ("eth only", dict(coins=("eth",)))]
if __name__ == "__main__":
    t0 = time.time()
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job, [(n, {**base, **k}) for n, k in J]): print(r)
    print(round(time.time() - t0, 1), "s")

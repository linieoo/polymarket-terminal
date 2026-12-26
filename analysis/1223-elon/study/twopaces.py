"""Whose pace? The market's own pace is read from its prices (the number of posts left that fits them best, with our spread of outcomes), then the bots' rules run with a mix of
our pace and the market's: 1 = ours as in t1 and t9, 0 = the market's middle and only our spread.   twopaces.py [make]   (needs the rows of allthree.py and six.py in /tmp)"""
import sys, pickle, math, glob, numpy as np
from scipy.special import betainc
def chances(mu, phi, L):
    """chance of every range; L = lowest number of every range less the posts so far (ranges follow each other, the last one is open)"""
    r = 1 / phi; q = r / (r + mu); k = np.maximum(L, 0.)
    below = np.where(L <= 0, 0., betainc(r[:, None], np.maximum(k, 1e-9), q[:, None]))  # chance of fewer than L more posts
    up = np.concatenate([below[:, 1:], np.ones((len(L), 1))], 1); return np.maximum(up - below, 0.)
def best(f, lo, hi, n, steps=34):
    """the minimum of f for every row at once (golden section)"""
    a, b = np.full(n, lo), np.full(n, hi); g = (math.sqrt(5) - 1) / 2; c, d = b - g * (b - a), a + g * (b - a); fc, fd = f(c), f(d)
    for _ in range(steps):
        s = fc < fd; b = np.where(s, d, b); a = np.where(s, a, c); c2 = b - g * (b - a); d2 = a + g * (b - a); x = np.where(s, c2, d2); fx = f(x)
        c, fc, d, fd = np.where(s, x, d), np.where(s, fx, fd), np.where(s, c, x), np.where(s, fc, fx)
    return (a + b) / 2
def fit(R):
    """adds phi (our spread), hers (the market's own number of posts left) to every row"""
    K = max(len(x["m"]) for x in R); BIG = 1e7; n = len(R); L = np.full((n, K), BIG); P = np.zeros((n, K)); M = np.zeros((n, K)); mu = np.array([max(float(x["mu"]), .05) for x in R])
    for j, x in enumerate(R):
        k = len(x["m"]); L[j, :k] = [b[0] - x["n"] for b in x["bins"]]; P[j, :k] = x["p"]; m = np.nan_to_num(np.asarray(x["m"], float)); M[j, :k] = m / max(m.sum(), 1e-9)
    ph = np.exp(best(lambda z: ((chances(mu, np.exp(z), L) - P) ** 2).sum(1), math.log(.003), math.log(6.), n)); err = np.abs(chances(mu, ph, L) - P).max(1)
    hers = np.exp(best(lambda z: ((chances(np.exp(z), ph, L) - M) ** 2).sum(1), math.log(.05), math.log(3000.), n))
    for j, x in enumerate(R): x["phi"], x["hers"], x["fiterr"] = ph[j], hers[j], err[j]
    print(n, "rows, our own chances met within", np.round(np.percentile(err, (50, 95, 99)), 4), "| ours / the market's number left, tenths", np.round(np.percentile(mu / hers, (10, 30, 50, 70, 90)), 2)); return L, mu, ph, hers
def mixed(R, L, mu, ph, hers, w):
    p = chances(np.exp(w * np.log(mu) + (1 - w) * np.log(hers)), ph, L); return [{**x, "p": p[j, :len(x["m"])] / max(p[j, :len(x["m"])].sum(), 1e-9)} for j, x in enumerate(R)]
def sets():
    six = [x for f in sorted(glob.glob("/tmp/six-*.pkl")) for x in pickle.load(open(f, "rb"))]
    return dict(Musk=(1., pickle.load(open("/tmp/all3-elon.pkl", "rb"))), Trump=(2., pickle.load(open("/tmp/all3-trump.pkl", "rb"))), others=(2., six))
if __name__ == "__main__":
    import rules; from rules import run, ts
    base = {-2: (.0045, .009, .011, .05), -1: (.0025, .0055, .009, .015), 0: (.0015, .0045, .006, .0105)}
    def cell(B):
        wk = {}
        for b in B: k = int((b["b"] - ts("2025-11-03T05:00:00Z")) // 604800); wk[k] = wk.get(k, 0) + b["pnl"]
        u = np.array([wk.get(i, 0) for i in range(min(wk), max(wk) + 1)]); c = sum(b["cost"] for b in B); t = u.mean() / (u.std(ddof=1) / math.sqrt(len(u)))
        return f"{len(B):5d} {100*u.sum()/c:+4.0f}% {u.mean():+5.0f}/w ±{u.std(ddof=1):3.0f} worst {u.min():5.0f} t{t:4.1f}", t
    A = {k: (s, R, fit(R)) for k, (s, R) in sets().items()}; print(f"{'':34s}", "   ".join(f"{k:44s}" for k in A), "t of all three")
    for nm, kw in (("t1: 3c, held", dict(th=.03)), ("t9: 1c and 25%, sold at +5c", dict(th=.01, rel=.25, out=.05))):
        for w in (1., .75, .5, .25, 0.):
            out = []
            for k, (s, R, z) in A.items(): rules.HS = {a: tuple(s * x for x in v) for a, v in base.items()}; out.append(cell(run(mixed(R, *z, w), **kw)))
            print(f"{nm if w == 1 else '':28s} {w:4.2f} ", "   ".join(f"{x[0]:44s}" for x in out), f"{sum(x[1] for x in out)/math.sqrt(3):5.1f}", flush=True)

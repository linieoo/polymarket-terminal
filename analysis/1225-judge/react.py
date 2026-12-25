"""Do the other makers react when somebody new comes with a bid and an offer?  Score of all others before and after, against the same market at moments with as much score and nobody new.   react.py TAPEDIR"""
import sys, collections, numpy as np, pandas as pd
from pathlib import Path
from multiprocessing import Pool as MP
sys.path.insert(0, "/home/user/ad/analysis/1222-slowmarkets"); sys.path.insert(0, "/home/user/polymarket-terminal/src"); import gzrows
D = Path(sys.argv[1]); terms = {}
for f in sorted(D.glob("terms*.gz")):
    for r in gzrows.rows(f): terms[r["c"]] = r
B = collections.defaultdict(list)
for f in sorted(D.glob("books-*.gz")):
    for r in gzrows.rows(f):
        if "c" in r: B[r["c"]].append((r["t"], r["b"], r["a"]))
def scan(c):
    k = terms[c]; v, least = k["v"] / 100, k["min"]; X = B[c]; out = []; seen = []  # per book: time, others' score, mid, entrants
    prev = None; S = []; E = []
    for t, b, a in X:
        gb = [p for p, s in b if s >= least]; ga = [p for p, s in a if s >= least]
        if not gb or not ga: S.append((t, np.nan)); prev = (t, dict(map(tuple, b)), dict(map(tuple, a))); continue
        m = (gb[0] + ga[0]) / 2; sc = lambda p: max(0., (v - abs(p - m)) / v) ** 2; tot = sum(sc(p) * s for side in (b, a) for p, s in side if s >= least) / 2; S.append((t, tot)); db, da = dict(map(tuple, b)), dict(map(tuple, a))
        if prev and t - prev[0] < 70 and .1 <= m <= .9:
            nb = [(p, round(s - prev[1].get(p, 0), 2)) for p, s in db.items() if s - prev[1].get(p, 0) >= least]; na = [(p, round(s - prev[2].get(p, 0), 2)) for p, s in da.items() if s - prev[2].get(p, 0) >= least]
            gone = {round(prev[1][p] - db.get(p, 0), 2) for p in prev[1] if prev[1][p] - db.get(p, 0) >= least} | {round(prev[2][p] - da.get(p, 0), 2) for p in prev[2] if prev[2][p] - da.get(p, 0) >= least}
            for p, n in nb:  # a pair of the same size, near the middle, that did not just move from elsewhere
                q = next((q for q, x in na if x == n), None)
                if q is not None and n not in gone and n <= 200 and sc(p) >= .1 and sc(q) >= .1: E.append((t, n * min(sc(p), sc(q)), n, p, q)); break
        prev = (t, db, da)
    if len(S) < 5: return []
    T, V = np.array([x[0] for x in S]), np.array([x[1] for x in S]); at = lambda s: V[np.maximum(np.searchsorted(T, s, "right") - 1, 0)]; g = np.arange(T[0] + 600, T[-1] - 1900, 300.)
    if not len(g): return []
    ent = np.array([e[0] for e in E]); base = np.nanmean(V)
    for s in g:  # quiet moments: nobody new within ten minutes before or a minute after
        if len(ent) and ((ent > s - 600) & (ent < s + 60)).any(): continue
        out.append((c, 0, s, at(s), 0., at(s + 300), at(s + 900), at(s + 1800), base))
    for t, sc_, n, p, q in E:
        if T[0] + 600 < t < T[-1] - 1900: before = at(t - 1); out.append((c, 1, t, before, sc_, at(t + 300), at(t + 900), at(t + 1800), base))
    return out
if __name__ == "__main__":
    cs = [c for c in B if c in terms]
    with MP(4) as P: R = [x for y in P.imap_unordered(scan, cs, chunksize=20) for x in y]
    R = pd.DataFrame(R, columns="c new t before mine m5 m15 m30 mean".split()); R = R[(R.before > 0) & R["mean"].gt(0)]; print(len(cs), "markets;", int(R.new.sum()), "newcomers with a pair of orders,", int((1 - R.new).sum()), "quiet moments"); R.to_pickle("react.pkl")
    R["lb"] = np.log(R.before / R["mean"]); R["event"] = R.c.map(lambda c: terms[c]["event"])
    print("newcomer's score against that of all others before: median", round((R[R.new == 1].mine / R[R.new == 1].before).median(), 2))
    for col in ("m5", "m15", "m30"):  # others' score after (the newcomer's own taken off while it may still be there: two readings)
        for name, own in (("newcomer still there", 1.), ("newcomer gone again", 0.)):
            Y = np.log(((R[col] - own * R.mine * R.new).clip(lower=.05 * R.before)) / R.before); X = np.c_[np.ones(len(R)), R.lb, R.lb ** 2, R.lb ** 3, R.new]; ok = np.isfinite(Y); b, *_ = np.linalg.lstsq(X[ok], Y[ok], rcond=None); e = Y[ok] - X[ok] @ b; XX = np.linalg.inv(X[ok].T @ X[ok]); u = pd.DataFrame(X[ok] * e.values[:, None]).groupby(R.event[ok].values).sum().values; se = np.sqrt(np.diag(XX @ u.T @ u @ XX))
            print(f"  {col[1:]:>3s} min later, {name:20s}: others' score {100*(np.exp(b[4])-1):+5.1f} % (t {b[4]/se[4]:+.1f}) against a quiet moment with as much score")

"""If the best offer in a reward market is closer to the middle, how many more takers come, and do they know more?  From the books of every 15 seconds and all trades.   takers.py TAPEDIR...
One row per market, side and minute: distance of the best order from the middle, whether somebody took it in the next minute, how much, and what the middle did then."""
import sys, collections, bisect, pickle
import numpy as np, pandas as pd
from pathlib import Path
sys.path.insert(0, "/home/user/ad/analysis/1222-slowmarkets"); import gzrows
LEAST = 5.
def tape(dirs):
    terms, books, trades = {}, collections.defaultdict(list), collections.defaultdict(list)
    for d in map(Path, dirs):
        for f in sorted(d.glob("terms*.gz")):
            for r in gzrows.rows(f): terms[r["c"]] = r
        for f in sorted(d.glob("books-*.gz")):
            for r in gzrows.rows(f):
                if "c" in r:
                    b = next((p for p, s in r["b"] if s >= LEAST), None); a = next((p for p, s in r["a"] if s >= LEAST), None)
                    x = books[r["c"]]
                    if not x or x[-1][1:] != (b, a): x.append((r["t"], b, a))
                else: books["rounds"].append(r["t"])
        for f in sorted(d.glob("trades-*.gz")):
            for r in gzrows.rows(f): trades[r["c"]].append(tuple(r["x"]))
    for c in trades: trades[c] = sorted(set(trades[c]))
    return terms, books, trades
if __name__ == "__main__":
    terms, books, trades = tape(sys.argv[1:]); R = sorted(books.pop("rounds")); print(len(books), "markets", len(R), "rounds", round((R[-1] - R[0]) / 3600, 1), "h", sum(map(len, trades.values())), "trades")
    out = []; grid = np.arange(R[0] + 60, R[-1] - 1800, 60.)
    for c, x in books.items():
        T = np.array([r[0] for r in x]); B = np.array([np.nan if r[1] is None else r[1] for r in x]); A = np.array([np.nan if r[2] is None else r[2] for r in x])
        i = np.searchsorted(T, grid, "right") - 1; ok = i >= 0; g = grid[ok]; i = i[ok]; b, a = B[i], A[i]; m = (a + b) / 2; j = np.searchsorted(T, g + 1800, "right") - 1; m30 = (A[j] + B[j]) / 2
        t = trades.get(c, []); tt = np.array([y[0] for y in t]); up = np.array([bool(y[1]) == bool(y[2]) for y in t]); pr = np.array([y[3] if y[1] else 1 - y[3] for y in t]); sz = np.array([y[4] for y in t])
        for side in (1, 0):
            w = up == bool(side) if len(t) else np.zeros(0, bool); q = tt[w] if len(t) else np.zeros(0); cs = np.r_[0, np.cumsum(sz[w])] if len(t) else np.zeros(1)
            lo, hi = np.searchsorted(q, g), np.searchsorted(q, g + 60)
            out.append(pd.DataFrame(dict(c=c, t=g, side=side, m=m, s=a - b, n=hi - lo, sh=cs[hi] - cs[lo], later=(m30 - m) * (1 if side else -1))))
    P = pd.concat(out); P["made"] = P.c.map(lambda c: terms[c].get("made")); P["v"] = P.c.map(lambda c: terms[c]["v"]); P["event"] = P.c.map(lambda c: terms[c]["event"]); P["rate"] = P.c.map(lambda c: terms[c]["rate"]); P["end"] = P.c.map(lambda c: terms[c]["end"])
    P.to_pickle("minutes.pkl"); print(P.shape); print(P[["s", "n", "sh", "later"]].describe().to_string())

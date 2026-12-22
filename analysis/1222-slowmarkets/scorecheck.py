"""Does our score of a book agree with the exchange's own market_competitiveness?  It is the sum of all makers' scores / the pool (22 Dec: correlation 0.95)."""
import sys, collections
sys.path.insert(0, "/home/user/ad/analysis/1222-slowmarkets"); sys.path.insert(0, "/home/user/polymarket-terminal/src")
import gzrows, numpy as np, pandas as pd
from polysim.rewards import middle, score, ONE_SIDE
from polysim.slowfeed import Book
D = "/home/user/audit/d/rt/rewardtape/"
terms = list(gzrows.rows(D + "terms.jsonl.gz"))
first = {}
for r in gzrows.rows(D + "books-20261222.jsonl.gz"):
    if "c" in r: first.setdefault(r["c"], []).append(r)
rows = []
for t in terms:
    b = next((x for x in first.get(t["c"], []) if x["t"] >= t["at"]), None)
    if not b or t.get("comp") is None: continue
    k = Book([tuple(x) for x in b["b"]], [tuple(x) for x in b["a"]]); v, least = t["v"] / 100, t["min"]
    m = middle(k, least)
    if m is None: rows.append((t["q"][:50], t["comp"], 0, 0, None, t["rate"], v, least, b["t"] - t["at"])); continue
    s = [sum(score(p, m, v) * q for p, q in side if q >= least) for side in (k.bids, k.asks)]
    q = max(min(s), max(s) / 3) if .1 <= m <= .9 else min(s)
    rows.append((t["q"][:50], t["comp"], sum(s) / 2, q, m, t["rate"], v, least, b["t"] - t["at"]))
X = pd.DataFrame(rows, columns="q comp mean qmin mid rate v least lag".split())
print(len(X), X.lag.describe().round(0).to_dict())
Y = X[(X.comp > 0) & (X["mean"] > 0)].copy()
print("spearman comp vs mean, qmin:", Y.comp.corr(Y["mean"], method="spearman").round(3), Y.comp.corr(Y.qmin, method="spearman").round(3))
for f in ("mean", "qmin"):
    for name, g in (("log", np.log(Y[f] + 1e-9)), ("log1p", np.log1p(Y[f])), ("log10 1p", np.log10(1 + Y[f])), ("raw", Y[f]), ("per rate", Y[f] / Y.rate), ("rate per", np.log1p(Y[f] / Y.rate)), ("log per least", np.log1p(Y[f] / Y.least))):
        print(f, name, "corr", np.corrcoef(Y.comp, g)[0, 1].round(3), "ratio median", np.median(Y.comp / np.where(np.abs(g) > 1e-9, g, np.nan)).round(3), "quartiles", np.nanpercentile(Y.comp / np.where(np.abs(g) > 1e-9, g, np.nan), [25, 75]).round(3))
pd.set_option("display.width", 200, "display.max_rows", 200)
print(X.sample(40, random_state=1).sort_values("comp").round(3).to_string(index=False))

"""Which markets ended Yes: from every settled share of every bot, else from the last look of the tape. -> newout/res.pkl {slug: 1/0}"""
import numpy as np, pandas as pd, sys
sys.path.insert(0, "/home/user/ad/analysis/1221-night/slow"); import tape
P = pd.read_pickle("newout/pos.pkl"); R = pd.read_pickle("newout/slowtape.pkl"); res = {}
x = P[P.win.notna() & P.slug.notna() & P["yes"].notna()]
for s, y, w in zip(x.slug, x["yes"], x.win): res[s] = int(bool(y) == bool(w))
n = len(res); a = b = bad = 0; D = "/home/user/audit/d/alltrades1226"
C = {c: pd.read_csv(f"{D}/min-{c.upper()}.csv.gz", header=None, names=["t", "o", "h", "l", "c", "v"]).set_index("t") for c in ("btc", "eth", "sol", "xrp")}
import re
def candle(s):  # hour/4h/day windows and strikes: end price against start or strike on the exchange's minutes
    co, kd = tape.kind(s); e = tape.end_of(s); d = C[co]
    if e not in d.index: return None
    m = re.match(r"\w+-updown-(\w+)-(\d+)", s)
    if m: st = int(m[2]); return (d.o[e] / d.o[st] - 1) if st in d.index else None
    k = re.search(r"above-([\d.kp-]+?)-on-", s)
    return None
for s, A in R.items():
    if s in res: 
        f = A[-1, 2]
        if tape.end_of(s) - A[-1, 0] < 120 and (f > .9 or f < .1): a += 1; bad += (f > .5) != bool(res[s])
        continue
    if tape.end_of(s) - A[-1, 0] < 240: res[s] = int(A[-1, 2] > .5) if (A[-1, 2] > .85 or A[-1, 2] < .15) else np.nan; b += 1
print(n, "from settled shares;", b, "from the last look of the tape (check on the known ones:", bad, "of", a, "wrong)"); print(pd.Series(list(res.values())).isna().sum(), "unknown of", len(res)); pd.to_pickle(res, "newout/res.pkl")
b = pd.read_pickle("newout/slowbuys.pkl"); y = b.slug.map(res); w = np.where(b["yes"] == True, y, 1 - y); b["win2"] = w; b["endc"] = 100 * (w - b.paid); b.to_pickle("newout/slowbuys.pkl"); print("buys without an end", b.endc.isna().sum(), "of", len(b))

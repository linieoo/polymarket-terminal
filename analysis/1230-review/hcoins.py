"""The hourly rule in the other coins: past trades of real takers, by gap; and 'follows the gap' (same side, quarter Kelly, $20 additions)."""
import numpy as np, pandas as pd
from hsize3 import topup, kelly, first
D = "/home/user/audit/slow/"; L = {"ETH 17 Sep-17 Nov": (pd.read_pickle(D + "oos-h-eth.pkl"), 1), "ETH 18 Nov-20 Dec": ([pd.read_pickle(D + "w4-1h-eth.pkl")] * 2, 1), "SOL 1 Oct-17 Nov": (pd.read_pickle(D + "win-h-sol.pkl"), 1), "XRP 7 Oct-17 Nov": (pd.read_pickle(D + "win-h-xrp.pkl"), 1), "BTC Sep-17 Nov": (pd.read_pickle(D + "oos-h-btc.pkl"), 1), "BTC 18 Nov-20 Dec": (pd.read_pickle(D + "hc.pkl"), 1)}
H = lambda x: (x.ret - .91 * (x.ret - x.hret)) / x.q
for n, (l, i) in L.items():
    for l0, l1 in ((7, 50), (4, 40)):
        a = l[i]; a = a[(a.left >= l0) & (a.left <= l1) & (a.q >= .5) & (a.q <= .98) & (a.edge >= .02) & (a.edge < .15) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable"); row = []
        for lo, hi in ((.02, .03), (.03, .05), (.05, .07), (.07, .10), (.10, .15)):
            x = a[(a.edge >= lo) & (a.edge < hi)].groupby("market").head(1); h = H(x); row.append(f"{100 * lo:.0f}-{100 * hi:.0f}c {len(x):4d} {100 * h.mean():+5.1f}% (t {h.mean() / h.std() * len(x) ** .5:+.1f})")
        for m in (.02, .05):
            x, u = topup(a[a.edge >= m], kelly(.25)); d = (x["T"] // 86400).astype(int); h = (H(x) * u).groupby(d).sum().reindex(range(int(a["T"].min() // 86400), int(a["T"].max() // 86400) + 1), fill_value=0.); r = (x.ret / x.q * u).groupby(d).sum(); row.append(f"grows {100 * m:.0f}c+: {100 * h.sum() / u.sum():+.1f}% ${h.mean():+.0f} a day t {h.mean() / h.std() * len(h) ** .5:+.1f}, raw ${r.sum() / len(h):+.0f}")
        print(f"{n:18} {l0}-{l1} min | " + " | ".join(row))

"""v36/v37 lost everything at 50-60c.  Is that where our price is wrong, or bad luck?  Past trades (side ahead, 5c+ under the fair price, first print a window and side), by price; and the live v bots."""
import numpy as np, pandas as pd, os
D = "/home/user/audit/slow/"; P = lambda f: pd.read_pickle(D + f + ".pkl")
def pick(o): return o[1] if isinstance(o, list) else o
S = {"1h BTC old": "oos-h-btc", "1h BTC new": "hc", "1h ETH old": "oos-h-eth", "1h ETH new": "w4-1h-eth", "1h SOL": "win-h-sol", "1h XRP": "win-h-xrp", "4h BTC": "win-f-btc", "4h ETH": "win-f-eth", "4h SOL": "win-f-sol", "4h XRP": "win-f-xrp", "4h BTC new": "w4-4h-btc", "4h ETH new": "w4-4h-eth"}
H = lambda x: (x.ret - .91 * (x.ret - x.hret)) / x.q
for m in (.03, .05):
    print(f"== {100 * m:.0f}c or more under our price: hedged % by price"); tot = {}
    for n, f in S.items():
        a = pick(P(f)); four = n.startswith("4h"); a = a[(a.left >= 4) & (a.left <= (240 if four else 50)) & (a.f >= .5) & (a.q >= .3) & (a.q <= .97) & (a.edge >= m) & (a.edge < .15) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable"); row = []
        for lo, hi in ((.3, .5), (.5, .55), (.55, .6), (.6, .7), (.7, .8), (.8, .9), (.9, .97)):
            x = a[(a.q >= lo) & (a.q < hi)].groupby(["market", "yes"]).head(1); h = H(x); tot.setdefault((four, lo, hi), []).append(h)
            row.append(f"{100 * lo:.0f}-{100 * hi:.0f}: {len(x):4d} {100 * h.mean():+5.1f}% ({h.mean() / h.std() * len(x) ** .5 if len(x) > 3 else 0:+.1f})")
        days = (a.ts.max() - a.ts.min()) / 86400; print(f"{n:11} {days:3.0f} d | " + " | ".join(row))
    for four in (False, True): print("ALL", "4h" if four else "1h", "   | " + " | ".join(f"{100 * k[1]:.0f}-{100 * k[2]:.0f}: {len(h):4d} {100 * h.mean():+5.1f}% ({h.mean() / h.std() * len(h) ** .5:+.1f})" for k, v in tot.items() if k[0] == four for h in [pd.concat(v)]))

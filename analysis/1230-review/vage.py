"""Does an old price hurt most near 50c?  Hourly windows, side ahead, 5c+ under our price seen with a price 0-5 s old: hedged % by price band."""
import numpy as np, pandas as pd
D = "/home/user/audit/slow/"; H = lambda x: (x.ret - .91 * (x.ret - x.hret)) / x.q
for n, f in (("BTC 1 Sep-17 Nov", "oos-h-btc"), ("BTC 18 Nov-20 Dec", "hc"), ("ETH 17 Sep-17 Nov", "oos-h-eth")):
    L = pd.read_pickle(D + f + ".pkl"); print("==", n)
    for l0, l1 in ((4, 40), (40, 50)):
        for i, a in enumerate(L):
            a = a[(a.left >= l0) & (a.left < l1) & (a.f >= .5) & (a.q >= .5) & (a.q <= .97) & (a.edge >= .05) & (a.edge < .15) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable"); row = []
            for lo, hi in ((.5, .6), (.6, .7), (.7, .97)): x = a[(a.q >= lo) & (a.q < hi)].groupby(["market", "yes"]).head(1); h = H(x); row.append(f"{100 * lo:.0f}-{100 * hi:.0f}: {len(x):4d} {100 * h.mean():+5.1f}% (t {h.mean() / h.std() * len(x) ** .5:+.1f})")
            print(f"  {l0}-{l1} min left, price {(0, 1, 2, 3, 5)[i]} s old | " + " | ".join(row))

"""The growing bet (quarter Kelly, same side, $20 additions) in the hourly windows of Ether, Solana and XRP and in the 4-hour windows, by least gap and age of the price."""
import numpy as np, pandas as pd
from hsize3 import topup, kelly
D = "/home/user/audit/slow/"; P = lambda f: pd.read_pickle(D + f + ".pkl"); H = lambda x: (x.ret - .91 * (x.ret - x.hret)) / x.q
S = {"1h ETH old": "oos-h-eth", "1h ETH new": "w4-1h-eth", "1h SOL": "win-h-sol", "1h XRP": "win-h-xrp", "4h BTC old": "win-f-btc", "4h ETH": "win-f-eth", "4h SOL": "win-f-sol", "4h XRP": "win-f-xrp", "4h BTC new": "w4-4h-btc", "4h ETH new": "w4-4h-eth"}
for n, f in S.items():
    L = P(f); L = L if isinstance(L, list) else [L]; four = n[0] == "4"
    for (l0, l1) in (((4, 40),) if not four else ((4, 240), (4, 120), (60, 240))):
        for i, a in enumerate(L):
            if len(L) == 5 and i not in (1, 3): continue
            row = []
            for m in (.02, .03, .04, .05):
                b = a[(a.left >= l0) & (a.left <= l1) & (a.f >= .5) & (a.q >= .5) & (a.q <= .97) & (a.edge >= m) & (a.edge < .15) & (a["size"] * a.q >= 5)].sort_values(["market", "ts"], kind="stable")
                if len(b) < 10: continue
                x, u = topup(b, kelly(.25)); e = x["T"].astype(int); g = pd.DataFrame(dict(h=H(x) * u, r=x.ret / x.q * u, u=u, e=e)).groupby("e").sum(); days = (a.ts.max() - a.ts.min()) / 86400
                row.append(f"{100 * m:.0f}c+ {len(g):4d} ends ${g.u.mean():3.0f} {100 * g.h.sum() / g.u.sum():+5.1f}% (t {g.h.mean() / g.h.std() * len(g) ** .5:+.1f}) raw {100 * g.r.sum() / g.u.sum():+5.1f}% ${g.h.sum() / days:+.0f}/day")
            print(f"{n:11} {l0}-{l1} min, set {i} | " + " | ".join(row))

"""The same with h9's own paper hours since 26 December (what it paid and how it ended)."""
import numpy as np, pandas as pd, sys
P = pd.read_pickle("/home/user/r32/out/all.pkl"); x = P[(P.bot == "h9") & ~P.open.astype(bool)].sort_values("tend").copy(); x["px"] = x.cost / x.sh; x["e"] = x.pnl / x.sh
B = pd.read_pickle("/home/user/r33/hbuys.pkl"); B = B[B.bot == "h9"].groupby("asset").edge.first(); x["gap"] = x.asset.map(B).astype(float).fillna(.06)
print(len(x), "hours, won", int((x.pnl > 0).sum()), "| paid", round(x.px.mean(), 3), "| settled after the end (min):", ((x.t1 / 1000 - x.tend) / 60).describe().round(1).to_dict() if x.t1.max() > 1e12 else (x.t1 - x.tend).describe().round(1).to_dict())
for start in (20, 50, 100):
    for how in ("quarter Kelly, at least 5 shares", "always 5 shares"):
        b = start; low = b; path = []
        for r in x.itertuples():
            c = r.px + .01 * r.px * (1 - r.px); sh = max(min(.25 * b * r.gap / (1 - c), 250) / c, 5) if how[0] == "q" else 5.0
            if sh * c > b: break
            b += sh * r.e; low = min(low, b); path.append(b)
        print(f"${start}: {how}: {len(path)} bets, ends at ${b:.2f}, lowest ${low:.2f}, highest ${max(path):.2f}")

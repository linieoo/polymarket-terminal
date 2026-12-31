import pandas as pd, numpy as np
O = pd.read_pickle("deplete.pkl")
for b in ("v4b", "v26", "v8w", "v36"):
    x = O[(O.bot == b) & O.known & (O["size"] > 0) & O.ret.abs().lt(50)]
    for k in (.5,):
        got = np.minimum(x.sh, x["size"] * k); print(f"{b:4} {len(x)} buys at the best offer on tape: half of it leaves {100 * (got * x.px).sum() / x.usd.sum():.0f}% of the money, profit {(got * x.px * x.ret).sum():+.0f} instead of {(x.usd * x.ret).sum():+.0f}; the best offer in the middle {x['size'].median():.0f} shares; 5 shares are at most half of it in {100 * (x['size'] >= 10).mean():.0f}%")

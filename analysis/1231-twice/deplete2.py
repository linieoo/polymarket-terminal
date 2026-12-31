import pandas as pd, numpy as np, bisect
from deplete import D
T = pd.read_pickle("tape_all.pkl"); out = []
for (b, a), x in D.sort_values("ts").groupby(["bot", "asset"]):
    s, yes = x.slug.iloc[0], bool(x.yes.iloc[0]); r = T.get(s)
    if not r: continue
    t = np.array([q[0] for q in r]); took = {}; last = None
    for f in x.itertuples():
        now = f.ts / 1000; i = bisect.bisect_right(t, now) - 1
        if i < 0 or now - t[i] > 40: last = None; continue
        for j in range(bisect.bisect_right(t, last) if last else i, i + 1):  # what happened to the offers since the last buy
            _, bid, bd, ask, ad, *_ = r[j]; p, usd = (ask, ad) if yes else ((round(1 - bid, 4), bd / bid * (1 - bid)) if bid else (None, 0))
            if p is None: continue
            size = usd / p if p else 0
            for lv in list(took):
                if lv < p - 1e-9: del took[lv]
                elif abs(lv - p) < 1e-9: took[lv] = min(took[lv], size)
        last = now; _, bid, bd, ask, ad, *_ = r[i]; p, usd = (ask, ad) if yes else ((round(1 - bid, 4), bd / bid * (1 - bid)) if bid else (None, 0))
        if p is None: continue
        lv = round(f.px, 4); size = usd / p; known = abs(p - f.px) < .0011
        free = size - took.get(p, 0.0) if known else np.nan
        over = max(f.sh - max(free, 0.0), 0.0) if known and p in took else 0.0
        out.append((b, a, f.ts, f.px, f.sh, f.usd, known, took.get(p, 0.0) if known else 0.0, size, over, f.ret)); took[p if known else lv] = took.get(p if known else lv, 0.0) + f.sh
O = pd.DataFrame(out, columns="bot asset ts px sh usd known took size over ret".split()); O.to_pickle("deplete.pkl")
for b, x in O.groupby("bot"):
    print(f"{b:4} {len(x):4} buys on tape (${x.usd.sum():.0f}); price on tape {100 * x.known.mean():.0f}%; part of the offer (middle) {100 * (x.sh / x['size'])[x.known].median():.0f}%; bought once more what was already gone: {(x.over > 0).sum()} buys, ${(x.over * x.px).sum():.0f} = {100 * (x.over * x.px).sum() / x.usd.sum():.1f}% of the money; result of those ${(x.over * x.px * x.ret).sum():+.0f}, of all ${(x.usd * x.ret).sum():+.0f}")

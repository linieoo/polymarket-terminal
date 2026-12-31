"""Sales and buys together, offers and bids that stay taken: every taker fill of the slow bots against the tape of best prices (a row every 5-30 s; the market's Yes side: bid, dollars, ask, dollars).
over = shares that the real book no longer had, because this bot had taken them before and nobody had put in new ones."""
import pandas as pd, numpy as np, bisect, sys
D = pd.read_pickle("slowfills.pkl"); T = pd.read_pickle("tape_all.pkl"); A = pd.read_pickle("/home/user/r32/out/all.pkl").drop_duplicates(["bot", "asset"]); W = pd.concat([A[["asset", "win", "yes"]], pd.read_pickle("/home/user/et/newout/pos.pkl")[["asset", "win", "yes"]] if "win" in pd.read_pickle("/home/user/et/newout/pos.pkl") else A[["asset", "win", "yes"]]]).dropna(subset=["win"]).drop_duplicates("asset").set_index("asset")
yes = pd.concat([A[["asset", "yes"]]]).drop_duplicates("asset").set_index("asset").yes; D["yes"] = D.asset.map(yes); D["win"] = D.asset.map(W.win); print("fills without a known side", D.yes.isna().sum(), "without result", D.win.isna().sum())
BOTS = sys.argv[1:] or "v26 v8w v8l v14 v36 v5h v12b".split(); out = []
for (b, a), x in D[D.bot.isin(BOTS) & D.yes.notna()].groupby(["bot", "asset"]):
    s, y = x.slug.iloc[0], bool(x.yes.iloc[0]); r = T.get(s)
    if not r: continue
    t = np.array([q[0] for q in r]); took = {"BUY": {}, "SELL": {}}; last = None
    def top(q, side):
        _, bid, bd, ask, ad = q[:5]
        if side == "BUY": return (ask, ad / ask if ask else 0) if y else ((round(1 - bid, 4), bd / bid) if bid else (None, 0))
        return (bid, bd / bid if bid else 0) if y else ((round(1 - ask, 4), ad / ask) if ask else (None, 0))
    for f in x.itertuples():
        now = f.ts / 1000; i = bisect.bisect_right(t, now) - 1
        if i < 0 or now - t[i] > 45: last = None; took = {"BUY": {}, "SELL": {}}; continue
        for j in range(bisect.bisect_right(t, last) if last else i, i + 1):
            for side in took:
                p, size = top(r[j], side)
                if p is None: continue
                for lv in list(took[side]):
                    if (lv < p - 1e-9) if side == "BUY" else (lv > p + 1e-9): del took[side][lv]  # better than the best there is: gone
                    elif abs(lv - p) < 1e-9: took[side][lv] = min(took[side][lv], size)
        last = now; p, size = top(r[i], f.side)
        if p is None: continue
        known = abs(p - f.px) < .0011; k = p if known else round(f.px, 4); had = took[f.side].get(k, 0.0)
        out.append((b, a, f.side, f.ts, f.px, f.sh, known, had, size, max(0.0, f.sh - max(size - had, 0.0)) if known and had else 0.0, f.fair, f.win)); took[f.side][k] = had + f.sh
O = pd.DataFrame(out, columns="bot asset side ts px sh known had size over fair win".split()); O.to_pickle("deplete3.pkl"); O["fee"] = .01 * O.px * (1 - O.px)
for (b, s), x in O.groupby(["bot", "side"]):
    k = x[x.known]; v = k[(k.over > 0)]; w = v[v.win.notna()]; sg = 1 if s == "SELL" else -1
    print(f"{b:4} {s:4} {len(x):4} on tape ${(x.sh * x.px).sum():6.0f}, price on tape {100 * x.known.mean():3.0f}% | taken once more: {len(v):4} ({100 * len(v) / max(len(k), 1):2.0f}%), ${(v.over * v.px).sum():5.0f} = {100 * (v.over * v.px).sum() / max((k.sh * k.px).sum(), 1):4.1f}% of the money checked | gained by it against our fair price {sg * (v.over * (v.px - sg * v.fee - v.fair)).sum():+6.1f}, against the result {sg * (w.over * (w.px - sg * w.fee - w.win.astype(float))).sum():+6.1f} | profit of all checked against the result {sg * (k[k.win.notna()].sh * (k[k.win.notna()].px - sg * k[k.win.notna()].fee - k[k.win.notna()].win.astype(float))).sum():+7.1f}")

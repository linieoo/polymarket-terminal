"""The h bots' buys against the book seconds later: were the shares still there, at what price, and what if we had come that late?"""
import pandas as pd, numpy as np
A = pd.read_pickle("feat1h.pkl").sort_values("ts"); D = pd.read_pickle("hbuys.pkl"); D = D[D.slug.str.contains("btc-updown-1h", na=False)].copy(); D["start"] = D.slug.str.extract(r"-(\d+)$")[0].astype(int)
R = pd.read_pickle("/home/user/r31/out/hb-1h.pkl").groupby("start").res.last(); G = {s: g for s, g in A.groupby("start")}
D["res"] = D.win.astype("float"); L = [f"{s}{i}{x}" for s in "ab" for i in range(1, 6) for x in "ps"]
def asks(row, up):  # five offers of the side bought: (price, shares)
    q = [(row[f"a{i}p"], row[f"a{i}s"]) if up else (1 - row[f"b{i}p"], row[f"b{i}s"]) for i in range(1, 6)]; return [(round(p, 4), s) for p, s in q if p == p and s == s and s > 0]
def buy(q, sh, top):  # shares and dollars got up to a price
    got = paid = 0.0
    for p, s in q:
        if p > top + 1e-9 or got >= sh - 1e-9: break
        t = min(s, sh - got); got += t; paid += t * p
    return got, paid
out = []
for r in D.groupby(["bot", "asset", "run", "ts"]).agg(px=("px", "max"), sh=("sh", "sum"), cost=("px", lambda x: (x * D.loc[x.index, "sh"]).sum()), up=("yes", "first"), limit=("limit", "max"), start=("start", "first"), win=("res", "first"), fee=("fee", "sum"), left_h=("left_h", "first")).reset_index().itertuples():
    g = G.get(r.start); 
    if g is None: continue
    t = g.ts.values; i = np.searchsorted(t, r.ts); o = dict(bot=r.bot, ts=r.ts, start=r.start, px=r.cost / r.sh, top=r.px, sh=r.sh, limit=r.limit, up=bool(r.up), win=r.win, fee=r.fee, left=(r.start + 3600 - r.ts / 1000) / 60)
    if i and r.ts - t[i - 1] < 12000: q = asks(g.iloc[i - 1], r.up); o["b_ask"] = q[0][0] if q else np.nan; o["b_there"] = sum(s for p, s in q if p <= r.px + 1e-9); o["b_age"] = r.ts - t[i - 1]
    for k in range(7):
        j = i + k
        if j < len(g) and t[j] - r.ts < 10500 * (k + 1): q = asks(g.iloc[j], r.up); o[f"dt{k}"] = t[j] - r.ts; o[f"ask{k}"] = q[0][0] if q else np.nan; o[f"there{k}"] = sum(s for p, s in q if p <= r.px + 1e-9); o[f"got{k}"], o[f"paid{k}"] = buy(q, r.sh, r.limit if r.limit == r.limit else r.px)
    out.append(o)
X = pd.DataFrame(out); X.to_pickle("hstay.pkl"); print(len(X), "orders filled;", X.groupby("bot").size().to_dict(), "| limit known", X.limit.notna().mean().round(2))
x = X[X.dt0.notna()]; print("check: offer 0-10 s before the buy <= paid + 1c:", (x.b_ask <= x.top + .011).mean().round(2))
for lo, hi in ((0, 2500), (2500, 5000), (5000, 7500), (7500, 10500)):
    y = x[(x.dt0 >= lo) & (x.dt0 < hi)]; print(f"  {lo/1000:.1f}-{hi/1000:.1f} s later ({len(y)}): 5 shares still there at our price {100*(y.there0 >= 5).mean():.0f}%, all of ours {100*(y.there0 >= y.sh).mean():.0f}%, best offer moved {100*(y.ask0 - y.top).mean():+.1f}c, {100*(y.ask0 - y.top).median():+.1f}c in the middle")

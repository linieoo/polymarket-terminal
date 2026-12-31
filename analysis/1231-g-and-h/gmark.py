"""Is g8b better than before, or luckier?  The price a few seconds after each buy (free of the result) against the price paid, and the losers against what the prices said."""
import pandas as pd, numpy as np
from scipy.stats import poisson, binom
x = pd.read_pickle("/home/user/r30/out/gluck.pkl"); print(x.bot.value_counts().to_dict())
B = pd.concat([pd.read_pickle(f"{d}/buys.pkl") for d in ("/home/user/et/newout", "/home/user/r30/out", "/home/user/r31/out")]); B = B[B.bot.isin(["g8b", "g8", "g10", "g11"]) & B.later.notna()]
L = pd.DataFrame(B.later.tolist(), index=B.index); print("marks a buy:", L.shape[1]); B = pd.concat([B, L.add_prefix("m")], axis=1); B["w"] = B.px * B.sh; B["fee_s"] = B.fee / B.sh
B["day"] = pd.to_datetime(B.ts - 18000000, unit="ms").dt.strftime("%m-%d"); PK = 1798520400000
for bot in ("g8b", "g11"):
    b = B[B.bot == bot]
    for n, c in (("before 29 Dec", b.ts < PK), ("since 29 Dec", b.ts >= PK)):
        q = b[c].groupby("asset").apply(lambda v: pd.Series({f"m{k}": np.average(pd.to_numeric(v[f"m{k}"], errors="coerce") - v.px - v.fee_s, weights=v.w) for k in range(L.shape[1])}), include_groups=False)
        print(bot, n, len(q), "windows: price later less what was paid (cents):", {k: f"{100 * q[k].mean():+.2f} (t {q[k].mean() / q[k].std() * q[k].notna().sum() ** .5:+.1f})" for k in q})
x["late"] = x.t >= PK
for bot in ("g8b", "g8", "g10", "g11"):
    for l, g in x[x.bot == bot].groupby("late"):
        k, m = (g.win == False).sum(), (1 - g.paid).sum(); print(bot, "since 29 Dec" if l else "before", len(g), "windows, side lost", k, "| prices said", round(m, 1), "| chance of so few:", round(poisson.cdf(k, m), 3), f"| pnl {g.pnl.sum():+.0f}, a window {g.pnl.mean():+.2f}, at the usual loss rate it would be", round(g.pnl[g.pnl > 0].mean() * len(g) * .957 - 219 * .043 * len(g)) if bot == "g8b" else "")
g = x[(x.bot == "g8b") & (x.exp < 300)]
for l, h in g.groupby("late"):
    print("since 29 Dec" if l else "before", " | ".join(f"{k.left}-{k.right}: {len(v)} buys, {(v.win == False).sum()} lost (prices {(1 - v.paid).sum():.1f}), {v.pnl.sum():+.0f}" for k, v in h.groupby(pd.cut(h.paid, [0, .9, .95, .97, .99]))))
h = g; print("all", " | ".join(f"{k.left}-{k.right}: {len(v)} buys, {(v.win == False).sum()} lost (prices {(1 - v.paid).sum():.1f}), {v.pnl.sum():+.0f}, staked {v.cost.sum():.0f}" for k, v in h.groupby(pd.cut(h.paid, [0, .9, .95, .97, .99]))))
e = x[x.bot == "g8b"].sort_values("t").pnl.cumsum(); print("g8b now", round(e.iloc[-1]), "deepest fall", round((e.cummax() - e).max()), "low since", round(e.min()))
y = x[x.bot == "g8b"].sort_values("t"); z = y[y.paid <= .97].pnl.cumsum(); print("without buys over 97c", round(z.iloc[-1]), "deepest fall", round((z.cummax() - z).max()), "buys", len(z))
r = (y.pnl < 0).values.astype(int); run = best = 0
for v in r: run = 0 if v else run + 1; best = max(best, run)
print("longest run without a loss", best, "| windows since the last loss", len(r) - 1 - np.flatnonzero(r)[-1], "| last losses", y[y.pnl < 0].tail(4)[["slug", "paid", "pnl"]].values.tolist())

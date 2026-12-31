"""Did the slow bots buy the same resting offer more than once?  polysim-slow and -far fill against the real book, which doesn't lose what a paper bot took.
Every buy of a bot at a price (within half a cent) it had already paid for the same share before, by how long ago; and what these buys earned."""
import pandas as pd, numpy as np
B = pd.concat([pd.read_pickle(f"{d}/buys.pkl") for d in ("/home/user/et/newout", "/home/user/r30/out", "/home/user/r31/out", "/home/user/r32/out")])
P = pd.read_pickle("/home/user/r32/out/all.pkl")[["bot", "asset", "win", "open", "sold", "pnl", "cost", "sh"]].rename(columns={"sh": "psh", "cost": "pcost"})
BOTS = "v4b v26 v12b v8w v8l v36 v38 v5h v14 t5 t11 h6 h10 h11".split(); B = B[B.bot.isin(BOTS)].drop_duplicates(["bot", "tid", "ts", "px", "sh"]).sort_values(["bot", "asset", "ts"])
g = B.groupby(["bot", "asset"]); rows = []
for (b, a), x in g:
    seen = []
    for r in x.itertuples():
        same = [t for t, p in seen if abs(p - r.px) < .0051]; rows.append((b, a, r.ts, r.px, r.sh, r.px * r.sh, (r.ts - max(same)) / 60000 if same else np.nan, len(seen), r.offered if hasattr(r, "offered") else np.nan, r.limit)); seen.append((r.ts, r.px))
D = pd.DataFrame(rows, columns="bot asset ts px sh usd again_min nth offered limit".split()).merge(P.drop_duplicates(["bot", "asset"]), on=["bot", "asset"], how="left"); D["ret"] = D.pnl / D.pcost
D.to_pickle("twice.pkl")
for b in BOTS:
    x = D[D.bot == b]; a = x.again_min.notna()
    if len(x): print(f"{b:4} {len(x):5} buys ${x.usd.sum():7.0f} | markets bought more than once {(x.groupby('asset').size() > 1).mean() * 100:3.0f}% | at a price it had paid there before: {a.sum():4} buys, {100 * x.usd[a].sum() / x.usd.sum():3.0f}% of the money; within 2 min {100 * x.usd[x.again_min <= 2].sum() / x.usd.sum():3.0f}%, 10 min {100 * x.usd[x.again_min <= 10].sum() / x.usd.sum():3.0f}%, an hour {100 * x.usd[x.again_min <= 60].sum() / x.usd.sum():3.0f}% | no result known {x.pnl.isna().sum()}")
print(B[B.bot == "v26"].head(3).T.to_string()[:1500])

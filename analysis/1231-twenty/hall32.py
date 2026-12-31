import pandas as pd, numpy as np
def load(o):
    P = pd.read_pickle(o + "/pos.pkl"); B = pd.read_pickle(o + "/buys.pkl"); P = P[P.bot.str.match(r"^h(3b|6|9|10|11)$")]; B = B[B.bot.isin(P.bot.unique())]
    f = B.sort_values("ts").groupby(["run", "bot", "asset"]).agg(limit=("limit", "first"), t=("ts", "first")).reset_index(); return P.merge(f, on=["run", "bot", "asset"])
X = pd.concat([load(d) for d in ("/home/user/et/newout", "/home/user/r30/out", "/home/user/r31/out", "/home/user/r32/out")], ignore_index=True); X = X[~X.open].drop_duplicates(["bot", "asset"], keep="last"); X["T"] = pd.to_numeric(X.slug.str.rsplit("-", n=1).str[1], errors="coerce").fillna((X.t / 1000) // 3600 * 3600).astype(int)
X["m"] = X.bot.map({"h3b": .02, "h6": .05, "h9": .05, "h10": .02, "h11": .02}); X.loc[(X.bot == "h11") & ((X["T"] + 3600 - X.t / 1000) > 2400), "m"] = .05; X["paid"] = X.cost / X.sh
X["fair"] = X.limit + X.m + .01 * X.limit * (1 - X.limit) + .005; X["gap"] = X.fair - X.paid - .01 * X.paid * (1 - X.paid)

import pandas as pd, numpy as np
def load(o, runs=None):
    P = pd.read_pickle(o + "/pos.pkl"); B = pd.read_pickle(o + "/buys.pkl"); P = P[P.bot.str.match(r"^h(3|3b|4|5|6|9|10|11)$")]; B = B[B.bot.isin(P.bot.unique())]
    f = B.sort_values("ts").groupby(["run", "bot", "asset"]).agg(limit=("limit", "first"), px0=("px", "first"), px=("px", "mean"), t=("ts", "first"), tl=("ts", "last")).reset_index(); return P.merge(f, on=["run", "bot", "asset"])
X = pd.concat([load("/home/user/et/newout"), load("/home/user/r30/out"), load("/home/user/r31/out")], ignore_index=True); X = X[~X.open].drop_duplicates(["bot", "asset"], keep="last"); X["T"] = X.slug.str.rsplit("-", n=1).str[1].astype(int)
X["m"] = X.bot.map(lambda b: {"h3": .02, "h3b": .02, "h4": .03, "h5": .03, "h6": .05, "h9": .05, "h10": .02, "h11": .02}[b]); X.loc[(X.bot == "h11") & ((X["T"] + 3600 - X.t / 1000) > 2400), "m"] = .05; X["paid"] = X.cost / X.sh
X["fair"] = X.limit + X.m + .01 * X.limit * (1 - X.limit) + .005; X["gap"] = X.fair - X.paid - .01 * X.paid * (1 - X.paid)

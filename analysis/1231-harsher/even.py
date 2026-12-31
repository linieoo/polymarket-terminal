"""By how many cents a share may real prices be worse before a bot's paper profit is gone?  And what share of tries came away empty."""
import pandas as pd, numpy as np
P = pd.read_pickle("/home/user/r32/out/all.pkl"); P = P[~P.open.astype(bool)]; R = pd.read_pickle("races.pkl")
RUN = "h3b h6 h9 h10 h11 g1 g7 g8 g8b g10 g11 g12 f1s f1sx f3s f4g a1fav v4b v8w v12b v26 k7 k9 k11".split()
g = P[P.bot.isin(RUN)].groupby("bot").agg(bets=("pnl", "size"), sh=("sh", "sum"), cost=("cost", "sum"), pnl=("pnl", "sum")); g["even_c"] = 100 * g.pnl / g.sh; g["pct"] = 100 * g.pnl / g.cost; g["1c dearer"] = g.pnl - g.sh * .01; g["2c dearer"] = g.pnl - g.sh * .02
e = R.assign(none=R.filled <= 0, some=(R.filled > 0) & (R.filled < .99 * R.wanted), p=R.filled / R.match_avail.replace(0, np.nan)).groupby("bot").agg(tries=("none", "size"), nothing=("none", "mean"), part=("some", "mean"), book=("p", "median"))
print(g.join(e).sort_values("even_c", ascending=False).round(2).to_string())

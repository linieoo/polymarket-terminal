"""g8b against h3b, hour by hour, next to what Bitcoin did: calm or wild, straight or back and forth."""
import numpy as np, pandas as pd, sys, glob
from scipy.stats import spearmanr
M = pd.concat([pd.read_csv(f, header=None, names="t o h l c v".split()) for f in sys.argv[1].split(",")]).drop_duplicates("t", keep="last").sort_values("t"); M["hr"] = M.t // 3600 * 3600
M["r"] = np.log(M.c / M.o)
H = M.groupby("hr").agg(o=("o", "first"), c=("c", "last"), hi=("h", "max"), lo=("l", "min"), rv=("r", lambda x: 1e4 * np.sqrt((x ** 2).sum())), path=("r", lambda x: 1e4 * x.abs().sum()), big=("r", lambda x: 1e4 * x.abs().max()), n=("t", "size"))
H["move"] = 1e4 * np.log(H.c / H.o); H["eff"] = H.move.abs() / H.rv  # how straight: the hour's move in units of its own volatility
P = pd.read_pickle(sys.argv[2]); P = P[~P.open & (P.svc == "fast")]; P["st"] = pd.to_numeric(P.slug.str.extract(r"-(\d{10})$")[0], errors="coerce"); P["hr"] = P.st // 3600 * 3600
for b in ("h3b", "g8b", "g8", "g10", "g11", "h9", "h6", "f4g", "g1"): H[b] = P[P.bot == b].groupby("hr").pnl.sum(); H["n_" + b] = P[P.bot == b].groupby("hr").size()
H = H[H.index >= P[P.bot == "h3b"].hr.min()]; H = H[H.n == 60]
if __name__ == "__main__":
    ny = pd.to_datetime(H.index - 18000, unit="s"); H["day"] = ny.strftime("%d %a"); pd.set_option("display.width", 250)
    d = H.groupby("day").agg(rv=("rv", "mean"), big=("big", "mean"), eff=("eff", "mean"), h3b=("h3b", "sum"), n=("n_h3b", "count"), h9=("h9", "sum"), h6=("h6", "sum"), g8b=("g8b", "sum"), ng=("n_g8b", "sum"), g11=("g11", "sum"), g10=("g10", "sum")).round(2); print(d.to_string())
    for b in ("h3b", "h6", "h9", "g8b", "g8", "g11"):
        x = H[H[b].notna()]; print(f"{b:4} hours {len(x):4} | rank link with volatility {spearmanr(x.rv, x[b])[0]:+.2f} (p {spearmanr(x.rv, x[b])[1]:.2f}), straightness {spearmanr(x.eff, x[b])[0]:+.2f} (p {spearmanr(x.eff, x[b])[1]:.3f}), largest minute {spearmanr(x.big, x[b])[0]:+.2f}")
        for c in ("rv", "eff"):
            q = pd.qcut(x[c], 3, labels=["low", "mid", "high"]); print("      by", c, {k: (round(v.sum()), len(v), round(v.mean(), 1)) for k, v in x.groupby(q, observed=True)[b]})
    x = H[H.h3b.notna() & H.g8b.notna()]; print("h3b against g8b by the hour", round(np.corrcoef(x.h3b, x.g8b)[0, 1], 2), "n", len(x), "| by the day", round(np.corrcoef(d.h3b, d.g8b)[0, 1], 2), "n", len(d))

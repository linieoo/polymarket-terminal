"""h bots: wins against what the prices had priced in, by NY day; and the straightness of those hours.  hluck.py POSPKL[,POSPKL] MINFILES [FROM_MS]"""
import sys, numpy as np, pandas as pd
P = pd.concat([pd.read_pickle(f) for f in sys.argv[1].split(",")]); P = P[(P.svc == "fast") & P.bot.str.match(r"^h(3b|6|9|10|11|2)$")]
P = P.sort_values("open").drop_duplicates(["bot", "asset"], keep="first"); P = P[~P.open]
M = pd.concat([pd.read_csv(f, header=None, names="t o h l c v".split()) for f in sys.argv[2].split(",")]).drop_duplicates("t", keep="last").sort_values("t").set_index("t")
P["T"] = P.slug.str.rsplit("-", n=1).str[1].astype(int); P["paid"] = P.cost / P.sh; P["day"] = pd.to_datetime(P["T"] - 18000, unit="s").dt.strftime("%m-%d")
if len(sys.argv) > 3: P = P[P.t0 >= int(sys.argv[3])]
def hour(s):
    g = M.loc[s:s + 3599]; r = np.log(g.c / g.o); rv = 1e4 * np.sqrt((r ** 2).sum()); mv = 1e4 * np.log(g.c.iloc[-1] / g.o.iloc[0]) if len(g) else np.nan
    return rv, mv, abs(mv) / rv if rv else np.nan, len(g)
H = {s: hour(s) for s in P["T"].unique()}
P["rv"], P["move"], P["eff"] = P["T"].map(lambda s: H[s][0]), P["T"].map(lambda s: H[s][1]), P["T"].map(lambda s: H[s][2])
if __name__ == "__main__":
    for b, g in P.groupby("bot"):
        print(f"== {b}: {len(g)} windows, won {(g.win == True).sum()}, prices said {g.paid.sum():.1f} (sd {np.sqrt((g.paid * (1 - g.paid)).sum()):.1f}); staked {g.cost.sum():.0f}, pnl {g.pnl.sum():+.0f} = {100 * g.pnl.sum() / g.cost.sum():+.1f}%")
        if b in ("h3b", "h9", "h10", "h11", "h6"): print(g.groupby("day").agg(n=("pnl", "size"), won=("win", lambda v: (v == True).sum()), said=("paid", "sum"), cost=("cost", "sum"), pnl=("pnl", "sum"), eff=("eff", "median"), rv=("rv", "median")).round(2).to_string())

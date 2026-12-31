"""g8b, g8, g10, g11: how many buys should have gone wrong, by the lead's own strength, and how many did?  gluck.py FOLDER[,FOLDER..] (pos.pkl + buys.pkl)"""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/polymarket-terminal/src")
from polysim.strategy.fair import leader_wrong
P, B = [], []
for o in sys.argv[1].split(","): P.append(pd.read_pickle(o + "/pos.pkl")); B.append(pd.read_pickle(o + "/buys.pkl"))
bots = sys.argv[2].split(",") if len(sys.argv) > 2 else ["g8b", "g8", "g10", "g11"]
P = pd.concat(P); B = pd.concat(B); P = P[P.bot.isin(bots) & ~P.open]; B = B[B.bot.isin(bots)]
P = P.sort_values("t0").drop_duplicates(["bot", "asset"], keep="last")
f = B.sort_values("ts").groupby(["bot", "asset"]).agg(z=("z", "first"), t=("ts", "first"), px=("px", "first"), lim=("limit", "first"), later=("later", "first")).reset_index()
x = P.merge(f, on=["bot", "asset"]); x["end"] = x.slug.str.rsplit("-", n=1).str[1].astype(int) + 300; x["left_s"] = x.end - x.t / 1000; x["paid"] = x.cost / x.sh
x["bad"] = [leader_wrong(abs(z), l) if z == z else np.nan for z, l in zip(x.z, x.left_s)]
x["fair"] = 1 - x.bad; x["margin"] = x.fair - x.paid - .05 * x.paid * (1 - x.paid) * (x.fee.sum() / max(1e-9, (.05 * x.paid * (1 - x.paid) * x.sh).sum()))
x["day"] = pd.to_datetime(x.t - 18000000, unit="ms").dt.strftime("%m-%d"); x["exp"] = x.sh * x.margin  # what the buy should bring on average
x.to_pickle("/home/user/r30/out/gluck.pkl")
if __name__ == "__main__":
    for b in bots:
        g = x[x.bot == b]; print(f"== {b}: {len(g)} windows, z known {g.z.notna().mean():.2f}, paid {g.paid.mean():.3f}, says {g.fair.mean():.3f}; lost {(g.pnl < 0).sum()} (expected by the leads {g.bad.sum():.1f}, priced in {(1 - g.paid).sum():.1f}); pnl {g.pnl.sum():+.0f}, should bring {g.exp.sum():+.0f}")
        d = g.groupby("day").agg(n=("pnl", "size"), lost=("pnl", lambda v: (v < 0).sum()), should=("bad", "sum"), priced=("paid", lambda v: (1 - v).sum()), pnl=("pnl", "sum"), exp=("exp", "sum"), paid=("paid", "mean"), z=("z", "median"), left=("left_s", "median"), avgloss=("pnl", lambda v: v[v < 0].mean()), avgwin=("pnl", lambda v: v[v > 0].mean())).round(3)
        print(d.to_string())

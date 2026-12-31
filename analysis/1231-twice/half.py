"""What is left of each fast bot if an order only ever gets half of what is offered when it arrives (the friend's Pulse does so)?  Paper orders of 26-31 Dec with their own results
(races.pkl, fills.pkl of analysis/1231-harsher; an order's id is only unique within a run).  What is left is valued at the average price paid: cautious, the cheaper half comes first."""
import pandas as pd, numpy as np
r = pd.read_pickle("/home/user/r33/races.pkl").drop_duplicates(["bot", "run", "order_id"]); f = pd.read_pickle("/home/user/r33/fills.pkl"); A = pd.read_pickle("/home/user/r32/out/all.pkl")
B = pd.concat([pd.read_pickle(f"{d}/buys.pkl") for d in ("/home/user/r30/out", "/home/user/r31/out", "/home/user/r32/out")]).drop_duplicates(["bot", "tid", "ts"])
A = A.sort_values("t0").groupby(["bot", "asset"]).agg(pnl=("pnl", "sum"), sh=("sh", "sum"), open=("open", "max")).reset_index(); A["pps"] = A.pnl / A.sh.where(A.sh > 0)
f["k"] = f.shares.round(2); B["k"] = B.sh.round(2)
f = f.merge(B[["bot", "ts", "k", "asset"]].drop_duplicates(["bot", "ts", "k"]), on=["bot", "ts", "k"], how="inner").drop_duplicates(["bot", "run", "order_id"])
r = r.merge(f[["bot", "run", "order_id", "asset"]], on=["bot", "run", "order_id"], how="left").merge(A[["bot", "asset", "pps", "open"]], on=["bot", "asset"], how="left")
if __name__ == "__main__":
    for b in "h3b h9 h6 h10 h11 g8b g12 g8 g10 g11 f4g".split():
        x = r[r.bot == b]; w = x[x.filled > 0]; known = w.pps.notna(); w = w[known]
        if not len(w): print(b, "nothing linked"); continue
        got = np.minimum(w.filled, w.match_avail * .5); a, z = (got * w.pps).sum(), (w.filled * w.pps).sum(); m, y = (got * w.avg_fill).sum(), (w.filled * w.avg_fill).sum(); s = x[x.match_avail > 0]
        print(f"{b:4} {len(x):4} orders, {len(w):4} filled and linked ({100 * known.mean():.0f}%), ${y:6.0f} | half: money {100 * m / y:3.0f}%, profit {a:+6.0f} (all {z:+6.0f}), per dollar {100 * a / m:+5.1f}% ({100 * z / y:+5.1f}%) | offer in the middle {s.match_avail.median():.0f} shares, 5 shares at most half of it {100 * (s.match_avail >= 10).mean():.0f}%, 25 shares {100 * (s.match_avail >= 50).mean():.0f}%")

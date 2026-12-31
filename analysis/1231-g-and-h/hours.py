"""Hour by hour since FROM: what Bitcoin did, what each h bot bought and when it turned, and the g bots next to it.   hours.py OUTDIR MINFILES FROM_S"""
import sys, numpy as np, pandas as pd
O, FROM = sys.argv[1], int(sys.argv[3]); P = pd.read_pickle(O + "/pos.pkl"); B = pd.read_pickle(O + "/buys.pkl")
M = pd.concat([pd.read_csv(f, header=None, names="t o h l c v".split()) for f in sys.argv[2].split(",")]).drop_duplicates("t", keep="last").sort_values("t").set_index("t")
hb = ["h3b", "h9", "h10", "h11", "h6"]; gb = ["g8b", "g8", "g10", "g11"]
P = P[P.svc.eq("fast") & P.bot.isin(hb + gb)].sort_values("open").drop_duplicates(["bot", "asset"], keep="first"); P["T"] = P.slug.str.rsplit("-", n=1).str[1].astype(int); P["hr"] = P["T"] // 3600 * 3600; P = P[P["T"] >= FROM]
f = B.sort_values("ts").groupby(["bot", "asset"]).agg(t=("ts", "first"), tl=("ts", "last"), lim=("limit", "first")).reset_index(); P = P.merge(f, on=["bot", "asset"], how="left"); P["paid"] = P.cost / P.sh
for hr in sorted(P.hr.unique()):
    g = M.loc[hr:hr + 3599]; o = g.o.iloc[0]; r = np.log(g.c / g.o); mv = 1e4 * np.log(g.c.iloc[-1] / o); rv = 1e4 * np.sqrt((r ** 2).sum()); side = np.sign(1e4 * np.log(g.c / o)); flips = int((side[side != 0].diff().abs() > 0).sum())
    q = P[P.hr == hr]; gs = " ".join(f"{b} {q[(q.bot == b) & ~q.open].pnl.sum():+.0f}({(q[(q.bot == b) & ~q.open].pnl < 0).sum()}/{len(q[(q.bot == b) & ~q.open])})" for b in gb if (q.bot == b).any())
    print(f"{pd.to_datetime(hr - 18000, unit='s'):%d %b %I %p} NY  BTC {mv:+5.0f} bp, volatility {rv:3.0f}, straight {abs(mv) / rv:.2f}, changed side {flips:2d}x | {gs}")
    for x in q[q.bot.isin(hb)].sort_values("t").itertuples():
        at = M.c.reindex([int(x.t / 1000) // 60 * 60 - 60]).iloc[0]; print(f"      {x.bot:4} {'Up  ' if x.yes else 'Down'} at {100 * x.paid:4.1f}c ${x.cost:4.0f} with {(hr + 3600 - x.t / 1000) / 60:4.1f} min left (last {(hr + 3600 - x.tl / 1000) / 60:4.1f}), lead {1e4 * np.log(at / o) * (1 if x.yes else -1):+4.0f} bp -> {'open' if x.open else ('won ' if x.win else 'LOST')} {x.pnl if not x.open else 0:+.0f}")

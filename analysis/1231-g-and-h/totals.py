import pandas as pd, numpy as np
P = pd.concat([pd.read_pickle("/home/user/r30/all.pkl"), pd.read_pickle("out/pos.pkl")]); P = P[P.svc == "fast"]
P = P.sort_values("open", kind="stable").drop_duplicates(["bot", "asset"], keep="first"); P = P[~P.open]; P["T"] = pd.to_numeric(P.slug.str.extract(r"-(\d{10})$")[0], errors="coerce"); P["day"] = pd.to_datetime(P["T"] - 18000, unit="s").dt.strftime("%m-%d"); P.to_pickle("out/all.pkl")
S = 1798628400
print(P[P.bot.isin(["g8b", "g8", "g10", "g11", "h3b", "h9", "h10", "h11", "h6"])].pivot_table(index="day", columns="bot", values="pnl", aggfunc="sum").round().to_string())
for n, a, b in (("since 30 Dec 6 AM NY", S, 9e9), ("before", 0, S), ("since the new bots, 30 Dec 7 AM NY", S + 3600, 9e9)):
    print("--", n)
    for bot in ["g8b", "g8", "g10", "g11", "h3b", "h9", "h10", "h11", "h6"]:
        x = P[(P.bot == bot) & (P["T"] >= a) & (P["T"] < b)]
        if len(x): w = x.groupby("T").pnl.sum(); print(f"{bot:4} {len(w):4} windows, up {(w > 0).sum()} ({100 * (w > 0).mean():.0f}%), {w.sum():+7.0f}, staked {x.cost.sum():8.0f} = {100 * w.sum() / x.cost.sum():+.1f}% | avg win {w[w > 0].mean():.0f} loss {w[w < 0].mean():.0f} | won {(x.win == True).sum()} of {len(x)}, prices said {(x.cost / x.sh).sum():.1f} (sd {np.sqrt((x.cost / x.sh * (1 - x.cost / x.sh)).sum()):.1f})")

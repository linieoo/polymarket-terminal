"""What did the bots buy around the server's short network breaks, and how did it end?  python breaks.py OUTDIR"""
import sys, calendar, time, pandas as pd, numpy as np
O = sys.argv[1]; P = pd.read_pickle(O + "/pos.pkl"); B = pd.read_pickle(O + "/buys.pkl")
T = ["2026-12-21 06:14:14", "2026-12-21 06:50:56", "2026-12-21 18:18:31", "2026-12-21 19:14:18", "2026-12-22 17:06:25", "2026-12-23 12:02:53", "2026-12-23 15:13:28", "2026-12-25 12:26:51", "2026-12-25 12:40:41"]
P["fam"] = P.bot.str.extract(r"^([a-z]+)")[0]; tot = 0
for s in T:
    a = calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S")) * 1000
    on = P[(P.t0 >= a - 20_000) & (P.t0 <= a + 120_000)]; held = P[(P.t0 < a) & (P.end * (1000 if P.end.max() < 1e11 else 1) > a) & (P.svc == "fast")]
    g = on.groupby("svc").pnl.agg(["size", "sum"]).round(0); tot += on.pnl.sum()
    print(s, "| bought within two minutes of it:", {k: (int(v["size"]), v["sum"]) for k, v in g.iterrows()}, "| fast bots' holdings through it:", len(held), round(held.pnl.sum(), 0), held.groupby("bot").pnl.sum().round(0).sort_values().head(4).to_dict())
print("all buys near a break together", round(tot))

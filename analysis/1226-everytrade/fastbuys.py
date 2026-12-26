"""All buys of the fast bots with window, time left, the fair price the bot really used, the end and the hedge.  python fastbuys.py OUTDIR"""
import sys, re, time, gzip, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/polymarket-terminal/src")
O = sys.argv[1]; D = "/home/user/audit/d/alltrades1226"
B = pd.read_pickle(O + "/buys.pkl"); P = pd.read_pickle(O + "/pos.pkl"); par = pd.read_pickle(O + "/params.pkl")
b = B[B.svc == "fast"].copy(); k = P[P.svc == "fast"].set_index(["run", "bot", "asset"])[["win", "yes", "tend", "slug"]]
b = b.join(k, on=["run", "bot", "asset"], rsuffix="_p"); b["slug"] = b.slug.fillna(b.slug_p)
m = b.slug.str.extract(r"-(\d+)([mh])-(\d{10})$"); b["dur"] = m[0].astype(float) * np.where(m[1] == "m", 60, 3600); b["start"] = m[2].astype(float); b["end"] = b.start + b.dur; b["left"] = b.end - b.ts / 1000
rate = np.where(b.dur >= 3600, .01, .05)
ve = np.array([par.get(r, {}).get(x, {}).get("value_edge", 0) or 0 for r, x in zip(b.run, b.bot)]); b["ve"] = ve
b["fair2"] = np.where(ve > 0, b.limit + ve + rate * b.limit * (1 - b.limit), np.nan); b["edge2"] = b.fair2 - b.px - b.fee / b.sh
b["pnl"] = np.where(b.win.isna(), np.nan, b.sh * (b.win == True) - b.px * b.sh - b.fee); b["r"] = b.pnl / (b.px * b.sh + b.fee)
# minute prices: a hedge against the coin's own move from the buy to the end
M = pd.read_csv(D + "/min-BTC.csv.gz", header=None, names=["t", "o", "h", "l", "c", "v"]).set_index("t"); px = M.c.copy(); px.index = px.index + 60
grid = np.arange(px.index[0], px.index[-1] + 1, 60); px = px.reindex(grid).ffill()
at = lambda t: np.interp(t, px.index.values, px.values)
t = b.ts / 1000; b["btc"] = at(t); b["btc_end"] = np.where(b.end <= px.index[-1], at(b.end), np.nan); b["mv"] = 1e4 * (b.btc_end / b.btc - 1); b["up2"] = b["yes"].astype(float)
b.to_pickle(O + "/fast.pkl"); print(len(b), "buys", b.win.isna().sum(), "without an end;", b.fair2.notna().sum(), "with the bot's own fair price")

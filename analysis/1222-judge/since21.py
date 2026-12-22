"""Every fast bot from 21 Dec 20:22 to 22 Dec 17:00 UTC (audit4/): profit a share held to the end or as sold, and what a bought share was worth 5 and 30 s later."""
import collections
import glob
import io
import json

import numpy as np
import pandas as pd
import zstandard

D, W = "/home/user/audit/d/rt/audit4/", "/home/user/audit/work/"
rd = lambda f, **k: pd.read_csv(io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(f, "rb"))), low_memory=False, **k)
runs = [f[len(D) + 5:-5] for f in sorted(glob.glob(D + "tele-*.json")) if "_20261221-2" in f or "_20261222" in f]
win, out = {}, []
for r in runs:
    for w, x in json.load(open(D + f"tele-{r}.json"))["wins"].items():
        win[w] = x.get("winner") or win.get(w)
    f, o = rd(D + f"fills-{r}.csv.zst"), rd(D + f"orders-{r}.csv.zst", usecols=["order_id", "window", "outcome"]).dropna(subset=["order_id"]).drop_duplicates("order_id")
    f["run"] = r
    out.append(f.merge(o, on="order_id", how="left"))
F = pd.concat(out, ignore_index=True)
N = pd.read_pickle(W + "F4all.pkl")
N = N[N.start > 1797800000].dropna(subset=["a1p", "b1p"]).sort_values("ts")
books = {k: (g.ts.values, ((g.a1p + g.b1p) / 2).values) for k, g in N.groupby(["series", "start"])}
F["series"], F["start"] = F.window.str.extract(r"btc-updown-(\d+m)-")[0], pd.to_numeric(F.window.str.rsplit("-", n=1).str[1])


def later(r, s):
    b = books.get((r.series, r.start))
    if b is None:
        return np.nan
    i = np.searchsorted(b[0], r.ts + 1000 * s)
    return np.nan if i >= len(b[0]) or b[0][i] > r.ts + 1000 * s + 4000 else b[1][i] if r.outcome == "Up" else 1 - b[1][i]


F["won"] = [float(win[w] == o) if win.get(w) else np.nan for w, o in zip(F.window, F.outcome)]
F["m5"], F["m30"] = [later(r, 5) for r in F.itertuples()], [later(r, 30) for r in F.itertuples()]
F["s"] = np.where(F.side == "BUY", 1, -1)
F["pnl"] = F.s * F.shares * (F.won - F.price) - F.fee
B = F[F.side == "BUY"].copy()
for m in ("m5", "m30"):
    B[m] = B[m] - B.price - B.fee / B.shares
g = F.groupby("bot").agg(windows=("window", "nunique"), pnl=("pnl", "sum"), missing=("won", lambda x: x.isna().sum()))
b = B.groupby("bot").agg(buys=("price", "size"), paid=("price", "mean"), usd=("price", lambda x: (x * B.loc[x.index, "shares"]).sum()), m5=("m5", lambda x: 100 * x.mean()), e5=("m5", lambda x: 100 * x.std() / max(1, x.count()) ** .5), m30=("m30", lambda x: 100 * x.mean()), e30=("m30", lambda x: 100 * x.std() / max(1, x.count()) ** .5))
T = b.join(g)
T["pct"] = 100 * T.pnl / T.usd
pd.set_option("display.width", 200, "display.max_rows", 100)
print(len(win), "windows,", len(F), "fills")
print(T.sort_values("m5", ascending=False)[["buys", "windows", "paid", "usd", "pnl", "pct", "m5", "e5", "m30", "e30", "missing"]].round(2).to_string())
print("\nthe largest single results")
F["at"] = pd.to_datetime(F.ts, unit="ms").dt.strftime("%d %H:%M:%S")
print(F[F.bot.isin(["g1", "g2", "g7", "g10", "s1", "a1fav"])].sort_values("pnl", ascending=False).head(12)[["bot", "at", "window", "outcome", "side", "price", "shares", "won", "pnl", "m5", "m30"]].to_string(index=False))
Q = F[~((F.price < 0.5) & F.bot.str.startswith("g"))]
print("\nthe g bots without fills under 50c:", Q[Q.bot.str.match(r"g\d")].groupby("bot").pnl.sum().round(1).to_dict())

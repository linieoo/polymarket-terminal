"""$20 (or more) and always the smallest order, 5 shares: 13-day stretches of the past, prices real takers paid.
v4b's rule (above/between, 15-120 min before noon NY, side ahead at 60-98c, 2c+ under our price; 1 Sep - 20 Dec), h3b's/h10's (hourly BTC; same days), g8's (5 min BTC, 1 Nov - 14 Dec, every third window)."""
import numpy as np, pandas as pd, sys
sys.path.insert(0, "/home/user/ad/analysis/1230-review"); S = "/home/user/audit/slow/"
def noon():
    o = []
    for c in ("btc", "eth", "sol", "xrp"):
        x = pd.read_pickle(S + f"oos-n-{c}.pkl")[1]; x = x[(x.edge >= .02) & (x.edge < .15) & x.q.between(.6, .98) & (x.left.between(15, 120)) & (x["size"] * x.q >= 5)].sort_values(["market", "ts"]).drop_duplicates("market"); o.append(x.assign(coin=c)[["market", "ts", "q", "T", "won", "edge", "coin"]])
    b = pd.read_pickle(S + "B3h.pkl"); b["left"] = (b["T"] - b.ts) / 60; b = b[(b.edge >= .02) & (b.edge < .15) & b.q.between(.6, .98) & b.left.between(15, 120) & (b["size"] * b.q >= 5)].sort_values(["market", "ts"]).drop_duplicates("market"); o.append(b.assign(coin="btc")[["market", "ts", "q", "T", "won", "edge", "coin"]])
    x = pd.concat(o).drop_duplicates("market"); return x.sort_values("ts")
from hgap import A as HA, ok
h = pd.concat([ok(L[1]).groupby("market").head(1) for L in HA.values()]).sort_values("T"); h = h.assign(ts=h.ts.astype(float))[["market", "ts", "q", "T", "won", "edge"]]; h["ts"] = np.where(h.ts > 1e11, h.ts / 1000, h.ts)
n = noon(); print("noon rule:", len(n), "buys on", n["T"].nunique(), "days", pd.to_datetime(n["T"].min(), unit="s").date(), pd.to_datetime(n["T"].max(), unit="s").date(), "paid", round(n.q.mean(), 3), "won", round(n.won.mean(), 3), "| result of 5 shares a buy", round((5 * (n.won - n.q - .01 * n.q * (1 - n.q))).sum(), 1), "|", n.coin.value_counts().to_dict())
print("hourly rule:", len(h), "buys, paid", round(h.q.mean(), 3), "won", round(h.won.mean(), 3), "result of 5 shares a buy", round((5 * (h.won - h.q - .01 * h.q * (1 - h.q))).sum(), 1))
def walk(x, start, t0, t1, most=99):
    """5 shares a buy as long as the money lasts; it comes back at the end of each market"""
    x = x[(x["T"] > t0) & (x["T"] <= t1)]; cash, due, wv, n, low = start, [], 0., 0, start
    for r in x.itertuples():
        for d in [d for d in due if d[0] <= r.ts]: cash += d[1]; due.remove(d)
        c = 5 * (r.q + .01 * r.q * (1 - r.q))
        if c > cash or len(due) >= most: continue
        cash -= c; due.append((r[4], 5. * r.won)); wv += 5 * r.q * (1 - r.q); n += 1; low = min(low, cash + sum(d[1] for d in due))
    return cash + sum(d[1] for d in due), wv, n, low
def stretches(x, start, name, most=99, days=13):
    a, b = int(x["T"].min()) - 1, int(x["T"].max()); R = np.array([walk(x, start, t, t + days * 86400, most) for t in range(a, b - days * 86400, 86400)])
    print(f"{name:44} ${start:4}: {len(R)} stretches of {days} days | {np.median(R[:, 2]):4.0f} bets, ends at {np.quantile(R[:, 0], .05):5.1f} / {np.median(R[:, 0]):5.1f} / {np.quantile(R[:, 0], .95):5.1f}, lower than the start in {100 * np.mean(R[:, 0] < start):3.0f}%, was under $5 in {100 * np.mean(R[:, 3] < 5):3.0f}%, lost half in {100 * np.mean(R[:, 3] < start / 2):3.0f}% | weighted ${np.median(R[:, 1]):4.0f}")
if __name__ == "__main__":
    for s in (20, 50, 100): stretches(n[["market", "ts", "q", "T", "won", "edge"]], s, "noon rule (v4b)")
    stretches(n[["market", "ts", "q", "T", "won", "edge"]], 20, "noon rule, two open at most", 2)
    for s in (20, 50, 100): stretches(h, s, "hourly rule (h3b, h10)")
    d = n.assign(u=5 * (n.won - n.q - .01 * n.q * (1 - n.q))).groupby("T").agg(u=("u", "sum"), k=("u", "size"), c=("q", lambda v: 5 * v.sum())); print("noon rule by day: up", round((d.u > 0).mean(), 2), "average", round(d.u.mean(), 2), "worst", d.u.nsmallest(4).round(1).tolist(), "buys a day", round(d.k.mean(), 1), "t", round(d.u.mean() / d.u.std() * len(d) ** .5, 1), "money at once", round(d.c.median(), 1), "most", round(d.c.max(), 1))

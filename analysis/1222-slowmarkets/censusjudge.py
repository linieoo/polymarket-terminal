"""What is left to everybody who is paid liquidity rewards, and how the thriftiest of them trade.  censusjudge.py DIR   (DIR: output of rewardcensus.py)

Pay for every share that was filled is the number to compare our paper bots with: rewards of a night against what the wallet's resting orders were filled on in the 24 hours before."""
import collections
import gzip
import json
import re
import sys
import time

import gzrows
import numpy as np
import pandas as pd

D = sys.argv[1].rstrip("/") + "/"
src = open(__file__.replace("censusjudge", "farmersjudge")).read()
exec(src[src.index("KIND = ["):src.index("wallets = list")])  # the same kinds of markets
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 200)

paid = {int(k): v for k, v in json.load(gzip.open(D + "paid.json.gz", "rt")).items()}
for n, x in sorted(paid.items()):
    v = np.sort(np.array(list(x.values())))[::-1]
    print(time.strftime("paid %a %d %b", time.gmtime(n * 86400)), f"{len(v)} wallets, ${v.sum():,.0f}; the first 10 get {v[:10].sum() / v.sum():.0%}, the first 100 {v[:100].sum() / v.sum():.0%};",
          " ".join(f">=${k}: {(v >= k).sum()}" for k in (1, 5, 20, 50, 100, 250, 1000)))
nights = sorted(paid)
last = paid[nights[-1]]

rows = []
for r in gzrows.rows(D + "stats.jsonl.gz"):
    p = (r["stats"] or {}).get("all_time_pnl")
    if p:
        rows.append(dict(w=r["w"], night=last[r["w"]], rew=p["reward_income"], vol=p["volume_usdc"], pos=p["position_pnl"], eco=p["economic_pnl"]))
S = pd.DataFrame(rows).set_index("w")
S["ratio"] = S.rew / S.vol.clip(lower=1)
S["farmer"] = S.ratio >= 0.01
print(f"\n{len(S)} wallets paid $5 or more last night: all time ${S.rew.sum():,.0f} of rewards, ${S.pos.sum():,.0f} from trading. Of them live on rewards (at least 1% of their volume): {S.farmer.sum()}, "
      f"${S[S.farmer].rew.sum():,.0f} of rewards, ${S[S.farmer].pos.sum():,.0f} from trading")
F = S[S.farmer]
g = F.groupby(pd.cut(F.night, [5, 10, 20, 50, 100, 250, 1000, 1e9], right=False))
print(pd.DataFrame(dict(wallets=g.size(), in_profit=g.eco.apply(lambda x: (x > 0).mean()), keep_median=g.apply(lambda x: (x.eco / x.rew).median()), keep_all=g.apply(lambda x: x.eco.sum() / x.rew.sum()), night_sum=g.night.sum())).round(2).to_string())
g = F.groupby(pd.cut(F.ratio, [.01, .02, .04, .08, .15, .3, 1e9], right=False))
print("\nby rewards as part of the volume")
print(pd.DataFrame(dict(wallets=g.size(), in_profit=g.eco.apply(lambda x: (x > 0).mean()), keep_all=g.apply(lambda x: x.eco.sum() / x.rew.sum()), trading_per_volume=g.apply(lambda x: x.pos.sum() / x.vol.sum()), night_median=g.night.median(), night_sum=g.night.sum())).round(3).to_string())

names = json.load(gzip.open(D + "names.json.gz", "rt"))
out, every = [], []
for r in gzrows.rows(D + "thrifty.jsonl.gz"):
    w, T = r["w"], pd.DataFrame(r["trades"], columns=["t", "c", "yes", "buy", "p", "n", "taker"])
    pay = [paid[n].get(w, 0.0) for n in nights]
    row = dict(w=w[:10], pay=np.mean(pay), money=r.get("cash", np.nan) + r.get("value", np.nan), ratio=r["ratio"], fills=len(T))
    if len(T):
        m = T[T.taker == 0]
        day = m[(m.t >= (nights[0] - 1) * 86400) & (m.t < nights[-1] * 86400)]  # what the nights paid for
        row |= dict(maker=len(m) / len(T), shares_day=day.n.sum() / len(nights), usd_day=(day.n * day.p).sum() / len(nights), cent_a_share=100 * sum(pay) / max(day.n.sum(), 1.0), markets=T.c.nunique(), size=m.n.median(),
                    edge=((T.p < .15) | (T.p > .85)).mean(), kinds=" ".join(f"{k} {v}" for k, v in collections.Counter(kind((names.get(c) or ["", ""])[1]) for c in m.c).most_common(3)))
        every.append(T.assign(w=w[:10]))
    out.append(row)
W = pd.DataFrame(out)
W["pay_of_money"] = W.pay / W.money.clip(lower=1)
print("\nthe thriftiest: pay a night, cash + shares, rewards as part of all volume, fills of 14 days, what their waiting orders were filled on a day, pay for a share filled (cents)")
print(W.sort_values("pay", ascending=False).round(3).to_string())
ok = W[W.shares_day.fillna(0) > 0]
print("\npay for a share filled, cents: quantiles", ok.cent_a_share.quantile([.1, .25, .5, .75, .9]).round(1).to_dict(), "| all together", round(100 * (ok.pay.sum()) / ok.shares_day.sum(), 2), "| nobody filled at all:", (W.shares_day.fillna(0) == 0).sum(), "wallets with", round(W[W.shares_day.fillna(0) == 0].pay.sum(), 1), "a night")
A = pd.concat(every)
A["kind"] = [kind((names.get(c) or ["", ""])[1]) for c in A.c]
m = A[A.taker == 0]
print("\nwhat they are filled on:", (m.groupby("kind").n.sum() / m.n.sum()).round(2).sort_values(ascending=False).to_dict())
A.to_pickle(D + "thrifty.pkl"); W.to_pickle(D + "wallets.pkl"); S.to_pickle(D + "stats.pkl")

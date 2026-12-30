"""The reward bots by New York day: all they own (cash + holdings at the bid/middle as the bot counts them + pay not booked yet), pay, and what trading cost."""
import gzip, json, collections, numpy as np, pandas as pd, sys
D = "/home/user/r30/d/rows-rewards.jsonl.gz"; ev, rw, fl, par = [], [], [], {}
for l in gzip.open(D, "rt"):
    d = json.loads(l); t = d.get("type")
    if t == "open_value": ev.append((d["bot_id"], d["ts"], d["value"], d["cost"], d["cash"], d.get("not_booked", 0), d.get("pays_a_day", 0)))
    elif t == "reward": rw.append((d["bot_id"], d["ts"], d["usd"], sum(v for k, v in (d.get("markets") or {}).items() if k == "before a stop")))
    elif t == "fill": fl.append((d["bot_id"], d["ts"], d["side"], d["slug"], d["asset"], d["price_u"] / 1e6, d["size_u"] / 1e6, d.get("liquidity")))
    elif t == "bot_run": par[d["bot_id"]] = d["params"]
E = pd.DataFrame(ev, columns="bot ts value cost cash nb pays".split()); R = pd.DataFrame(rw, columns="bot ts usd stop".split()); F = pd.DataFrame(fl, columns="bot ts side slug asset px sh liq".split())
pd.to_pickle((E, R, F, par), "/home/user/r30/out/rew.pkl")
day = lambda ts: ((ts / 1000 - 5 * 3600) // 86400).astype(int); E["d"], R["d"], F["d"] = day(E.ts), day(R.ts), day(F.ts); E["own"] = E.value + E.cash + E.nb
name = lambda d: pd.Timestamp(d * 86400, unit="s").strftime("%d")
o = E.sort_values("ts").groupby(["bot", "d"]).own.last().unstack(); o.columns = [name(c) for c in o.columns]; ch = o.diff(axis=1); ch[o.columns[0]] = o[o.columns[0]] - pd.Series({b: par[b]["bankroll"] for b in o.index}); ch = ch[o.columns]
p = R.groupby(["bot", "d"]).usd.sum().unstack().fillna(0); p.columns = [name(c) for c in p.columns]; pays = E.groupby(["bot", "d"]).pays.mean().unstack(); pays.columns = [name(c) for c in pays.columns]; n = F.groupby(["bot", "d"]).size().unstack().fillna(0).astype(int); n.columns = [name(c) for c in n.columns]
order = sorted(o.index, key=lambda b: int(b[1:])); pd.set_option("display.width", 250)
print("change of all it owns, by day (New York)"); print(ch.loc[order].round(0).assign(all=ch.sum(axis=1).round(0)).to_string())
print("pay booked"); print(p.reindex(order).round(0).to_string()); print("pay rate per day as the bot counts it, mean of the day"); print(pays.loc[order].round(0).to_string()); print("fills"); print(n.reindex(order).to_string())

"""Reward bots: which kinds of markets and events win and lose, rewards included.  python rew.py DATADIR (new) -> tables; reads the older middles too"""
import sys, gzip, orjson, collections, re, time, bisect, numpy as np, pandas as pd, os
D = sys.argv[1]; A = "/home/user/audit/d/"; bots = None
mids = collections.defaultdict(list)
for f in (A + "judge1225/rewards-middles.jsonl.gz", A + "noon1225/rewards-middles.jsonl.gz", D + "/middles-rewards.jsonl.gz"):
    if not os.path.exists(f): continue
    for l in gzip.open(f, "rb"):
        try: r = orjson.loads(l)
        except ValueError: continue
        for c, m in r["m"].items(): mids[c].append((r["ts"], m))
for v in mids.values(): v.sort()
def mid(c, t):
    v = mids.get(c)
    if not v: return np.nan
    i = bisect.bisect_right(v, (t, 9)) - 1
    return v[i][1] if i >= 0 else np.nan
last = {c: v[-1][1] for c, v in mids.items()}
KIND = [("someone says a word", r"-say-|mention"), ("AI models", r"gemini|gpt|grok|claude|llama|model|openai|anthropic|openrouter|deepseek|xai"), ("films, music, games", r"box-office|weekend|billboard|spotify|netflix|steam|skin|album|song|gross|oscar|golden-globe|grammy|movie|rotten|hunger|game-awards|show|season|episode"),
        ("economy, stocks", r"rate|gdp|inflation|cpi|kospi|close-above|close-at|fed-|jobs|unemployment|usd|rials|nvidia|tesla|ipo|market-cap|earnings|h100|bank-of|stock|gold|oil|spx|nasdaq"), ("war, foreign policy", r"strike|military|ceasefire|hormuz|houthi|russia|ukraine|iran|israel|china|taiwan|venezuela|invade|troops|nato|crimea|hezbollah|hamas|nuclear|ship"),
        ("politics", r"elect|president|minister|nominee|out-as|resign|pardon|sign|senate|house|trump|governor|mayor|party|vote|cabinet|court|bill|insult|chairperson|congress|musk"), ("sports", r"nfl|nba|win-the|champion|league|cup|playoff|join|coach|mvp|transfer|united|fc-"), ("nature, space, health", r"earthquake|measles|weather|temperature|hurricane|spacex|launch|starship|volcano|flu|covid|storm|snow"), ("crypto", r"bitcoin|ethereum|solana|token|airdrop|crypto|fdv")]
kind = lambda s: next((k for k, p in KIND if re.search(p, s)), "other")
F, RW, OV, INFO, R0 = [], collections.Counter(), collections.defaultdict(list), {}, {}
for l in gzip.open(D + "/rows-rewards.jsonl.gz", "rb"):
    r = orjson.loads(l); t = r.get("type")
    if t == "fill": m = r["market_info"]; INFO[r["market"]] = (m["slug"], m.get("event") or m["slug"], m.get("end"), m.get("rate"), m.get("volume")); F.append((r["ts"], r["bot_id"], r["market"], r["asset"] == m["yes"], r["side"] == "BUY", r["price_u"] / 1e6, r["size_u"] / 1e6, r["source"], float(r["fee"])))
    elif t == "reward":
        for s, u in r["markets"].items(): RW[r["bot_id"], s] += u; R0[r["bot_id"]] = R0.get(r["bot_id"], 0) + u
    elif t == "open_value": OV[r["bot_id"]].append((r["ts"], r["cash"] + r["value"]))
    elif t == "settlement": F.append((r["ts"], r["bot_id"], r["market"], None, False, 1.0 if r["winner"] else 0.0, float(r["payout"]) if r["winner"] else 0.0, "end", 0.0))
slug2c = {v[0]: k for k, v in INFO.items()}
X = pd.DataFrame(F, columns="ts bot c yes buy p n src fee".split()); X.to_pickle("rewfills.pkl")
B = X[X.buy.astype(bool)].copy(); s = np.where(B.yes, 1, -1); B["m0"] = [mid(c, t) for c, t in zip(B.c, B.ts)]; B["m30"] = [mid(c, t + 1800_000) if c in mids and mids[c][-1][0] >= t + 1700_000 else np.nan for c, t in zip(B.c, B.ts)]; B["mE"] = [last.get(c, np.nan) for c in B.c]
val = lambda m: np.where(B.yes, m, 1 - m)
B["d30"] = 100 * (val(B.m30) - B.p); B["dE"] = 100 * (val(B.mE) - B.p); B["slug"] = [INFO[c][0] for c in B.c]; B["event"] = [INFO[c][1] for c in B.c]; B["kind"] = [kind(x + " " + e) for x, e in zip(B.slug, B.event)]; B["usd30"] = B.d30 * B.n / 100
B.to_pickle("rewbuys.pkl")
rew = collections.Counter(); 
for (b, s_), u in RW.items(): c = slug2c.get(s_, s_); rew[INFO[c][1] if c in INFO else s_] += u
rk = collections.Counter()
for (b, s_), u in RW.items(): c = slug2c.get(s_, s_); rk[kind(s_ + " " + (INFO[c][1] if c in INFO else ""))] += u
print("KIND OF MARKET: fills, after 30 minutes, rewards")
for k, g in B.groupby("kind"):
    e = g.groupby("event").d30.mean().dropna(); print(f"  {k:24} {len(g):6d} fills {g.event.nunique():4d} events, a share after 30 min {g.d30.mean():+5.1f}c (events: {e.mean():+5.1f} ±{1.96 * e.std() / max(1, len(e)) ** .5:3.1f}), money {g.usd30.sum():+8.0f}, rewards {rk[k]:+8.0f}, net {g.usd30.sum() + rk[k]:+8.0f}")
print("\nHOURS TO THE END, age, price, size of the daily reward (rate), volume")
B["left_d"] = [((INFO[c][2] or np.nan) - t / 1000) / 86400 for c, t in zip(B.c, B.ts)]; B["rate"] = [INFO[c][3] for c in B.c]; B["vol"] = [INFO[c][4] for c in B.c]
for nm, by in (("days left", pd.cut(B.left_d, [0, 2, 4, 7, 14, 30, 90, 1000])), ("price of what was bought", pd.cut(B.p, [0, .1, .2, .3, .5, .7, .8, .9, 1])), ("daily pay of the market", pd.cut(B.rate, [0, 5, 20, 50, 100, 200, 1e5])), ("volume traded so far", pd.cut(B.vol, [0, 500, 2000, 5000, 10000, 25000, 1e9])), ("New York hour", [time.gmtime(t / 1000 - 18000).tm_hour // 3 * 3 for t in B.ts]), ("day", [time.strftime("%d %a", time.gmtime(t / 1000 - 18000)) for t in B.ts]), ("how it was filled", B.src)):
    print(" by", nm)
    for k, g in B.groupby(by, observed=True):
        e = g.groupby("event").d30.mean().dropna(); print(f"   {str(k):18} {len(g):6d} fills, {g.d30.mean():+5.1f}c (events {e.mean():+5.1f} ±{1.96 * e.std() / max(1, len(e)) ** .5:3.1f}), money {g.usd30.sum():+7.0f}")

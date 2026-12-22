"""What would a small two-sided quote earn in each market that pays liquidity rewards, and what would price moves cost it?  rank.py DIR [shares-dollars, default 200]

Rewards (docs.polymarket.com/programs/liquidity-rewards): every minute each maker's orders within the market's `max spread` v of the middle score ((v - distance) / v)^2 x shares; the smaller side counts, a single side for a third
(only while the middle is between 10 and 90c); the day's pool is shared by score. The books do not name the makers: the others together are taken as the average of both sides (pessimistic; the smaller side would be the optimistic reading).
Costs: the quote is renewed every 5 minutes at the middle -+ d; whenever the next price lies beyond it, it was filled and is worth less by the rest of the move. Fills without a move (which earn d) are left out."""
import gzip, json, sys, math, numpy as np, pandas as pd
D = sys.argv[1]; USD = float(sys.argv[2]) if len(sys.argv) > 2 else 200.
g = lambda m, *ks: next((m[k] for k in ks if m.get(k) is not None), None)
MK = json.load(gzip.open(D + "/markets.json.gz", "rt")); B = {}; PX = {}
for f in ("books-1.jsonl.gz", "books-2.jsonl.gz"):
    for l in gzip.open(f"{D}/{f}", "rt"): b = json.loads(l); B.setdefault(str(b["asset_id"]), []).append(b)
for l in gzip.open(D + "/prices.jsonl.gz", "rt"): r = json.loads(l); PX[r["token"]] = np.array(r["points"], float).reshape(-1, 2)
def side(rows, best): r = sorted(((float(x["price"]), float(x["size"])) for x in rows or []), reverse=best); return r
def scores(m, k):
    """middle, tick, Q of the bid side and of the ask side of the first outcome, best bid and ask"""
    t = [str(x.get("token_id") or x.get("tokenId")) for x in m["tokens"]]; v, mn = float(g(m, "rewards_max_spread", "rewardsMaxSpread") or 0) / 100, float(g(m, "rewards_min_size", "rewardsMinSize") or 0)
    if not v or any(len(B.get(x, [])) <= k for x in t[:1]): return None
    b = B[t[0]][k]; bids, asks = side(b["bids"], True), side(b["asks"], False)
    if not bids or not asks: return None
    bb = next((p for p, s in bids if s >= mn), None); aa = next((p for p, s in asks if s >= mn), None)
    if bb is None or aa is None: return None
    mid = (bb + aa) / 2; S = lambda p: max(0., (v - abs(p - mid)) / v) ** 2 if abs(p - mid) < v else 0.
    # the second outcome's book is this one mirrored: counted once
    return mid, float(b.get("tick_size") or .01), sum(S(p) * s for p, s in bids if s >= mn), sum(S(p) * s for p, s in asks if s >= mn), bids[0][0], asks[0][0], v, mn, S
R = []
for m in MK:
    rate = sum(float(c.get("rate_per_day") or c.get("rewards_daily_rate") or 0) for c in g(m, "rewards_config", "rewardsConfig") or [])
    if rate <= 0 or not m.get("tokens"): continue
    s = [x for x in (scores(m, 0), scores(m, 1)) if x]
    if not s: R.append(dict(q=g(m, "question", "market_slug"), rate=rate)); continue
    mid, tick, q1, q2, bb, aa, v, mn, S = s[-1]; n = max(mn, USD / max(.05, 1 - (aa - bb))); d = max((aa - bb) / 2, tick / 2); q1, q2 = np.mean([x[2] for x in s]), np.mean([x[3] for x in s]); mine = S(mid - d) * n; others = (q1 + q2) / 2; share = mine / (mine + others) if mine else 0.
    p = PX.get(str(m["tokens"][0].get("token_id") or m["tokens"][0].get("tokenId"))); cost = days = np.nan
    if p is not None and len(p) > 50: dp = np.abs(np.diff(p[:, 1])); days = (p[-1, 0] - p[0, 0]) / 86400; cost = n * np.maximum(0, dp - d).sum() / max(days, .5)
    R.append(dict(q=g(m, "question", "market_slug"), rate=rate, mid=mid, spread=aa - bb, v=v, min=mn, n=n, cap=n * (bb + 1 - aa), others=others, share=share, income=rate * share, cost=cost, net=rate * share - cost, vol=float(g(m, "volume_24hr", "volume24hr") or 0), end=str(g(m, "end_date", "endDate"))[:10], days=days))
P = pd.DataFrame(R); P.to_pickle("/home/user/audit/rewards/rank.pkl"); P["ret"] = P.net / P.cap; P["q"] = P.q.str[:70]
print(len(P), "markets,", round(P.rate.sum()), "dollars a day; with a full book", P.mid.notna().sum()); pd.set_option("display.width", 250)
K = P[P.net.notna() & (P.cap <= 5 * USD)]; print("with a week of prices:", len(K), "| net > 0:", (K.net > 0).sum(), "| sum of the 10 / 20 / 40 best nets $/day:", *(round(K.net.nlargest(i).sum(), 1) for i in (10, 20, 40)), "| on capital", *(round(K.nlargest(i, "net").cap.sum()) for i in (10, 20, 40)))
print(K.nlargest(40, "net")[["q", "rate", "mid", "spread", "v", "min", "cap", "share", "income", "cost", "net", "ret", "vol", "end"]].round(3).to_string(index=False))

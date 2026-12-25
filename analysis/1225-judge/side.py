"""The reward bots today: rewards, trading and the events that cost most, since 01:00 AM and since 8 AM New York."""
import gzip, orjson, collections, time, sys
EV = {}; F = []; R = collections.Counter(); O = collections.defaultdict(list); L = {}; seen = set(); ST = []
for f in ("judge1225/rewards-telemetry.jsonl.gz", "noon1225/rewards-telemetry.jsonl.gz"):
    for l in gzip.open(f"/home/user/audit/d/{f}", "rb"):
        r = orjson.loads(l); y = r["type"]
        if r["ts"] < 1798174800000: continue
        if y in ("fill", "reward", "open_value", "settlement"):
            k = (y, r["bot_id"], r["ts"], r.get("trade_id") or r.get("asset") or "")
            if k in seen: continue
            seen.add(k)
        if y == "reward": R[r["bot_id"], int((r["ts"] / 1000 - 5 * 3600) // 3600 % 24)] += r["usd"]
        elif y == "open_value": O[r["bot_id"]].append((r["ts"], r["cash"] + r["value"]))
        elif y == "fill": m = r["market_info"]; F.append((r["ts"], r["bot_id"], r["market"], r["asset"] == m["yes"], r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, r["source"], float(r["fee"]), m.get("event"), r["slug"]))
        elif y == "settlement": ST.append(r)
import pickle; pickle.dump((F, R, O), open("side.pkl", "wb"))
mids = collections.defaultdict(list)
for f in ("judge1225/rewards-middles.jsonl.gz", "noon1225/rewards-middles.jsonl.gz"):
    for l in gzip.open(f"/home/user/audit/d/{f}", "rb"):
        r = orjson.loads(l)
        if r["ts"] >= 1798170000000:
            for c, m in r["m"].items(): mids[c].append((r["ts"], m))
print("bot    total 1 AM   8 AM    now | rewards since 1 AM, since 8 AM | trading since 1 AM, since 8 AM")
at = lambda v, t: next((x for s, x in v if s >= t), v[-1][1])
for b in sorted(O, key=lambda b: int(b[1:])):
    v = sorted(O[b]); a, e, n = at(v, 1798178400000), at(v, 1798203600000), v[-1][1]; r1 = sum(u for (x, h), u in R.items() if x == b and h >= 1); r8 = sum(u for (x, h), u in R.items() if x == b and h >= 8)
    print(f"{b:5s} {a:8.0f} {e:8.0f} {n:8.0f} | {r1:6.1f} {r8:6.1f} | {n-a-r1:+7.1f} {n-e-r8:+7.1f}")
E = collections.Counter(); N = collections.Counter(); B = collections.defaultdict(set); EX = {}
for t, b, c, yes, side, p, n, src, fee, ev, slug in F:
    if t < 1798178400000 or c not in mids: continue
    m = mids[c][-1][1]; v = m if yes else 1 - m; g = (v - p if side == "BUY" else p - v) * n - fee; E[ev or slug] += g; N[ev or slug] += 1; B[ev or slug].add(b); EX[ev or slug] = slug
print("\nfills since 1 AM at the newest middle:", round(sum(E.values())), "dollars; worst events")
for k, v in sorted(E.items(), key=lambda x: x[1])[:9]: print(f"  {v:+7.1f} {N[k]:4d} fills {len(B[k]):2d} bots  {EX[k][:90]}")
print("best events"); [print(f"  {v:+7.1f} {N[k]:4d} fills {len(B[k]):2d} bots  {EX[k][:90]}") for k, v in sorted(E.items(), key=lambda x: -x[1])[:5]]

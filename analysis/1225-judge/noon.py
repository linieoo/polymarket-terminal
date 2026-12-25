"""What the slow bots lost this morning (25 Dec from 13:00 UTC): by end of the market, side and bot.   noon.py FOLDER"""
import sys, gzip, json, orjson, collections, time, numpy as np, pandas as pd, subprocess, shutil, os
D = sys.argv[1]; T0 = 1798205400000 if len(sys.argv) < 3 else int(sys.argv[2])  # 13:30 UTC
ny = lambda s: time.strftime("%H:%M", time.gmtime(s - 5 * 3600))
os.makedirs("/home/user/slow25/noon", exist_ok=True)
src = open("/home/user/slow25/results.py").read().replace("/home/user/slow25/", "/home/user/slow25/noon/"); open("/home/user/slow25/noon/results.py", "w").write(src)
print(subprocess.run([sys.executable, "/home/user/slow25/noon/results.py", f"{D}/slow-telemetry.jsonl.gz"], capture_output=True, text=True).stdout.strip())
W = json.load(open("/home/user/slow25/noon/results.json")); F = []; OV = collections.defaultdict(list)
for l in gzip.open(f"{D}/slow-telemetry.jsonl.gz", "rb"):
    r = orjson.loads(l); t = r["type"]
    if t == "open_value": OV[r["bot_id"]].append((r["ts"], r["cash"] + r["value"]))
    if t != "fill": continue
    m = r.get("market_info") or {}; F.append((r["bot_id"], r["slug"], m.get("coin"), m.get("kind"), m.get("end"), r["ts"], r["asset"] == m.get("yes"), r["side"], r["price_u"] / 1e6, r["size_u"] / 1e6, float(r["fee"]), r.get("fair"), r["liquidity"]))
F = pd.DataFrame(F, columns="bot slug coin kind T ts yes act p n fee fair liq".split()); F["won"] = [np.nan if W.get(s) is None else float(W[s] == int(y)) for s, y in zip(F.slug, F.yes)]; F.to_pickle("/home/user/slow25/noon/fills.pkl")
B = F[(F.act == "BUY") & (F.ts >= T0)].copy(); B["cost"] = B.p * B.n + B.fee; B["pnl"] = B.won * B.n - B.cost; B["side"] = np.where(B.p >= .5, "ahead", "behind")
print("\nCOINS (first, low, high, last)"); P = collections.defaultdict(list)
f = sorted(x for x in os.listdir(D) if x.startswith("slow-books"))[-1]
for i, l in enumerate(gzip.open(f"{D}/{f}", "rt")):
    if i % 12 == 0:
        r = json.loads(l); [P[c].append((r[0], v)) for c, v in r[1].items() if v]
for c, v in P.items():
    print(c, " ".join(f"{ny(t)} {x:.6g}" for t, x in v if False), end=""); a = np.array(v); hrs = sorted(set((a[:, 0] // 3600).astype(int))); print("  " + " ".join(f"{ny(h*3600)}={a[(a[:,0]//3600).astype(int)==h][0,1]:.6g}" for h in hrs[-10:]))
print("\nEVERY OFFER ONCE since 8:30 AM, held to the end: by end of the market"); A = B[(B.liq == "taker") & B.won.notna()].copy(); A["b5"] = A.ts // 300000; A = A.sort_values("ts").drop_duplicates(["slug", "yes", "b5"]); A["c"] = 100 * (A.won - A.p - A.fee / A.n)
for (T, k), g in A.groupby(["T", "kind"]):
    print(f"  {ny(T)} {k:8s}", " | ".join(f"{s}: {len(h):3d} buys, {h.c.mean():+6.1f}c, Yes {h.yes.mean():.0%}, won {h.won.mean():.0%}" for s, h in g.groupby("side")))
def j(g): m = g.c.mean(); se = np.sqrt(((g.c - m).groupby(g["T"]).sum() ** 2).sum()) / len(g); return f"{len(g)} buys {g['T'].nunique()} ends {m:+.1f}c (+-{se:.1f}) = {100 * g.c.sum() / 100 / (g.p + g.fee / g.n).sum():+.1f}%"
for s, g in A.groupby("side"): print(s, j(g))
print("\nBY BOT: total at 8:30 AM, now; result of its buys held to the end; early sales against holding")
S = F[(F.act == "SELL") & (F.ts >= T0) & F.won.notna()].copy(); S["c"] = (S.p - S.fee / S.n - S.won) * S.n
for b in ("v9", "v9h", "v9s", "v15", "v15b", "v17", "v17b", "v28", "v30", "v31", "v34", "v34b", "v35", "v35b", "v8", "v8w", "v6"):
    v = [x for x in OV.get(b, [])]; g = B[(B.bot == b) & B.won.notna()]
    if v: a = [x for x in v if x[0] >= T0]; print(f"  {b:5s} {a[0][1]:7.0f} -> {v[-1][1]:7.0f} | {len(g):3d} buys ${g.cost.sum():6.0f} held {g.pnl.sum():+7.0f} | sales {S[S.bot == b].c.sum():+7.0f} against holding | " + " ".join(f"{ny(T)} {x:+.0f}" for T, x in g.groupby("T").pnl.sum().items()))
print("\nv9h, every buy"); g = B[B.bot == "v9h"].sort_values("ts")
for x in g.itertuples(): print(f"  {ny(x.ts/1000)} {x.slug[:52]:52s} {'Yes' if x.yes else 'No ':3s} {x.n:6.1f} at {100*x.p:4.1f}c fair {100*(x.fair or 0):4.1f}c ${x.cost:5.1f} ends {ny(x.T)} {'?' if x.won != x.won else 'won ' if x.won else 'lost'} {0 if x.pnl != x.pnl else x.pnl:+6.1f}")

"""Every buy of the slow bots since 22 Dec at the real end of its market (one a market, side and 5 minutes): by gap, side and kind. Cents a share after the fee and per dollar."""
import gzip, json, orjson, collections, numpy as np, pandas as pd
W = json.load(open("/home/user/slowcheck/results.json")); R = []; T0 = 1797913980000
for l in gzip.open("/home/user/audit/d/slow1224/slow-telemetry.jsonl.gz", "rb"):
    if b'"type":"fill"' not in l and b'"type": "fill"' not in l: continue
    r = orjson.loads(l); m = r["market_info"]
    if r["type"] != "fill" or r["side"] != "BUY" or r["ts"] < T0 or not r.get("fair") or not m.get("kind"): continue
    s = r["slug"]; w = W.get(s); yes = r["asset"] == m["yes"]; p = r["price_u"] / 1e6; n = r["size_u"] / 1e6; fee = float(r["fee"]) / n
    R.append((r["bot_id"], s, m["coin"], m["kind"], m["end"], r["ts"] / 1000, yes, p, fee, n, r["fair"], r["fair"] - p - fee, r["liquidity"], np.nan if w is None else float(w == int(yes)), r.get("coin_moved")))
B = pd.DataFrame(R, columns="bot slug coin kind T ts yes p fee n fair gap liq won moved".split()); B.to_pickle("/home/user/slowcheck/fills.pkl")
print(len(B), "buys; result known by kind:", {k: f"{g.won.notna().mean():.0%} of {g.slug.nunique()}" for k, g in B.groupby("kind")})
def j(g):
    c = 100 * (g.won - g.p - g.fee); m = c.mean(); u = (c - m).groupby(g["T"]).sum(); se = np.sqrt((u ** 2).sum()) / len(g); return f"{len(g):4d} in {g.slug.nunique():3d}: said {100*g.gap.mean():4.1f}c, got {m:+5.1f}c (+-{se:3.1f}) = {100*c.sum()/100/(g.p+g.fee).sum():+5.1f}%"
A = B[(B.liq == "taker") & B.won.notna()].copy(); A["b5"] = A.ts // 300; A = A.sort_values("ts").drop_duplicates(["slug", "yes", "b5"]); A["side"] = np.where(A.p >= .5, "leader", "behind")
if __name__ == "__main__":
    for kd in ("1h", "4h", "strikes", "noon", "15m"):
        for s in ("leader", "behind"):
            g = A[(A.kind == kd) & (A.side == s)]; print(f"{kd:8s}{s:7s} all {j(g)}")
            for lo, hi in ((0, .03), (.03, .04), (.04, .06), (.06, .1), (.1, 1)):
                h = g[(g.gap >= lo) & (g.gap < hi)]
                if len(h) > 12: print(f"          {100*lo:3.0f}-{100*hi:3.0f}c {j(h)}")

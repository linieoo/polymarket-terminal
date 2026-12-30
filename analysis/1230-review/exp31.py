"""The e bots' own buys since the fix: middle of the book at the buy, later and now, by how old the expert's buy was."""
import gzip, json, sys, glob, collections, numpy as np, pandas as pd
D = sys.argv[1]; T = collections.defaultdict(list)
for f in sorted(glob.glob(D + "/views-*.jsonl.gz")):
    for l in gzip.open(f, "rt"):
        try: r = json.loads(l)
        except ValueError: continue
        for t, (b, a) in r["tops"].items(): T[t].append((r["ts"], b[0] if b else np.nan, a[0] if a else np.nan))
T = {k: np.array(sorted(v), float) for k, v in T.items()}; fix = 1798415520; F, W = [], {}
for l in gzip.open("/home/user/r30/d/tele-experts.jsonl.gz", "rt"):
    d = json.loads(l)
    if d.get("type") == "settlement": W[d["asset"]] = 1.0 if d["winner"] else 0.0
    if d.get("type") == "fill" and d["side"] == "BUY": F.append((d["bot_id"], d["asset"], d["slug"], d["ts"] / 1000, d["price_u"] / 1e6, d["size_u"] / 1e6, d["expert"], d["skill"], d["age_h"], d["due_h"], d["market_info"]["kind"], d["ask"]))
F = pd.DataFrame(F, columns="bot tok slug ts px sh expert skill age due kind ask".split()); R = []
for r in F.itertuples():
    V = T.get(r.tok); o = dict(m0=np.nan, m1=np.nan, m8=np.nan, m24=np.nan, last=np.nan, before=np.nan)
    if V is not None:
        mid = (np.nan_to_num(V[:, 1], nan=0) + np.nan_to_num(V[:, 2], nan=1)) / 2; i = np.searchsorted(V[:, 0], r.ts) - 1
        if i >= 0 and r.ts - V[i, 0] < 900: o["m0"] = mid[i]
        for h in (1, 8, 24):
            j = np.searchsorted(V[:, 0], r.ts + 3600 * h)
            if j < len(V): o[f"m{h}"] = mid[j]
        s = np.searchsorted(V[:, 0], r.ts - r.age * 3600); o["before"] = mid[s] if s < len(V) and V[s, 0] <= r.ts else np.nan; o["last"] = mid[-1]
    if r.tok in W: o["last"] = W[r.tok]
    R.append(o)
F = pd.concat([F, pd.DataFrame(R)], axis=1); F["new"] = F.ts >= fix; F.to_pickle("/home/user/r30/out/ebuys.pkl")
U = F[F.new].sort_values("ts").drop_duplicates(["tok", "px"]); print(len(F), "buys;", F.new.sum(), "since the fix;", len(U), "different ones")
c = lambda x: f"{100 * x.mean():+5.1f}c (t {x.mean() / x.std() * len(x) ** .5:+.1f}, {len(x)})" if len(x) > 2 else "-"
def show(x, n): print(f"{n:28} {len(x):3d} paid {x.px.mean():.3f}, expert {x.expert.mean():.3f}, skill {x.skill.mean():.1f} | middle less price paid: at the buy {c((x.m0 - x.px).dropna())}, 1 h {c((x.m1 - x.px).dropna())}, 8 h {c((x.m8 - x.px).dropna())}, 24 h {c((x.m24 - x.px).dropna())}, now {c((x['last'] - x.px).dropna())} = {100 * ((x['last'] - x.px) * x.sh).sum() / (x.px * x.sh).sum():+.1f}%")
show(U, "all"); 
for lo, hi in ((0, .1), (.1, 1), (1, 4), (4, 12), (12, 25)): show(U[(U.age >= lo) & (U.age < hi)], f"expert's buy {lo}-{hi} h old")
U = U.assign(drop=U.px - U.expert)
for lo, hi in ((-.2, -.03), (-.03, -.005), (-.005, .005), (.005, .02), (.02, .04)): show(U[(U["drop"] >= lo) & (U["drop"] < hi)], f"paid {100 * lo:+.1f} to {100 * hi:+.1f}c over his")
show(U[U.skill >= 2], "skill 2+"); show(U[U.skill < 2], "skill under 2")
for k, x in U.groupby("kind"): show(x, k) if len(x) > 7 else None
for lo, hi in ((0, .15), (.15, .4), (.4, .6), (.6, .8), (.8, .97)): show(U[(U.px >= lo) & (U.px < hi)], f"price {lo}-{hi}")
u = U[["slug", "px", "expert", "age", "m0", "last", "kind"]].assign(gain=lambda d: d["last"] - d.px).sort_values("gain"); print(u.head(14).round(3).to_string()); print(u.tail(8).round(3).to_string())

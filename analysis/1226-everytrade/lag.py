"""Did the server or the network cost money?  python lag.py DATADIR OUTDIR"""
import sys, gzip, orjson, numpy as np, pandas as pd, time
D, O = sys.argv[1:3]; H = []
for l in gzip.open(D + "/health.jsonl.gz", "rb"):
    try: r = orjson.loads(l)
    except ValueError: continue
    if r.get("type") == "spike" or "own_ms" not in r: continue
    H.append((r["run"], r["ts"], *[x if x is not None else np.nan for x in r["own_ms"]], *[x if x is not None else np.nan for x in r["feed_ms"]], r.get("stall_ms"), r.get("steal"), r.get("iowait"), r.get("load"), r.get("mem_free_mb"), r.get("rss_mb"), r.get("cpu"), bool(r.get("lag")), r.get("cause"), r.get("frames")))
H = pd.DataFrame(H, columns="run ts o50 o90 omax f50 f90 fmax stall steal iowait load mem rss cpu lag cause frames".split()).sort_values("ts"); H.to_pickle(O + "/health.pkl")
ny = lambda t: time.strftime("%d %a", time.gmtime(t / 1000 - 5 * 3600))
H["day"] = [ny(t) for t in H.ts]; print(f"{len(H)} rows of 10 s, {time.strftime('%d %b %H:%M', time.gmtime(H.ts.min() / 1000))} to {time.strftime('%d %b %H:%M', time.gmtime(H.ts.max() / 1000))} UTC")
print(H.groupby("day").agg(rows=("ts", "size"), own_p50=("o50", "median"), own_p90=("o90", "median"), feed_p50=("f50", "median"), feed_p90=("f90", "median"), feed_p90_95=("f90", lambda x: x.quantile(.95)), stall95=("stall", lambda x: x.quantile(.95)), steal=("steal", "mean"), load=("load", "mean"), memfree=("mem", "min"), rss=("rss", "max"), lag=("lag", "mean")).round(3).to_string())
print("causes", H[H.lag].cause.value_counts().to_dict())
B = pd.read_pickle(O + "/buys.pkl"); B = B[B.svc == "fast"].sort_values("ts"); P = pd.read_pickle(O + "/pos.pkl")
X = pd.merge_asof(B, H[["ts", "o90", "f90", "fmax", "stall", "lag", "steal"]].sort_values("ts"), on="ts", direction="forward", tolerance=20000)
X = X.merge(P[P.svc == "fast"][["bot", "run", "asset", "win", "pnl", "n"]], on=["bot", "run", "asset"], how="left"); X["m5"] = [100 * (l[1] - p - f / s) if isinstance(l, (list, tuple)) and len(l) > 1 and l[1] is not None else np.nan for l, p, f, s in zip(X.later, X.px, X.fee, X.sh)]
X["ret"] = 100 * (X.win.astype(float) - X.px - X.fee / X.sh); X.to_pickle(O + "/fastbuys.pkl")
def show(name, by):
    print("\n" + name)
    for k, g in X.groupby(by, observed=True):
        w = g.groupby(["run", "slug"]).agg(m=("m5", "mean"), r=("ret", "mean")).dropna(how="all"); n = len(w)
        print(f"  {str(k):18} {len(g):6d} buys, {n:5d} windows, 5 s later {w.m.mean():+5.2f}c (±{1.96 * w.m.std() / max(1, w.m.notna().sum()) ** .5:4.2f}), at the end {w.r.mean():+5.1f}c (±{1.96 * w.r.std() / max(1, w.r.notna().sum()) ** .5:4.1f})")
show("fast bots' buys by the delay of Polymarket's prices at that moment (p90 of the 10 s)", pd.cut(X.f90, [0, 15, 25, 50, 150, 500, 1e9]))
show("by our own delay (p90, ms)", pd.cut(X.o90, [-1, 1, 3, 10, 50, 200, 1e9])); show("by the longest pause of our program (ms)", pd.cut(X.stall, [-1, 10, 50, 200, 1000, 1e9]))

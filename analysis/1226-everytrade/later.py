"""What a fast bot's share is worth later on (middle of the book), minutes after the buy, without the end's luck.  python later.py OUTDIR 'REGEX of bots' [minutes...]"""
import sys, re, glob, io, numpy as np, pandas as pd, zstandard
O, rx = sys.argv[1:3]; mins = [float(x) for x in sys.argv[3:]] or [1/6, 1, 3, 5, 10, 20]
D = "/home/user/audit/d/alltrades1226"
def csv(f): return pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(f, "rb")).read()), dtype={"order_id": str, "did": str})
try: F = pd.read_pickle(O + "/feat_mid.pkl")
except FileNotFoundError:
    L = []
    for f in sorted(glob.glob(D + "/feat-*.csv.zst")):
        x = csv(f); x = x[x.b1p.notna() & x.a1p.notna()][["ts", "start", "series", "secs_left", "k", "spot", "mean", "b1p", "a1p", "p_up", "sigma"]]; x["mid"] = (x.b1p + x.a1p) / 2; L.append(x)
    F = pd.concat(L, ignore_index=True).sort_values(["start", "series", "ts"]); F.to_pickle(O + "/feat_mid.pkl")
b = pd.read_pickle(O + "/fast.pkl"); b = b[b.bot.str.match(rx) & (b.start > 0)].copy(); b["ser"] = np.where(b.dur >= 3600, (b.dur // 3600).fillna(0).astype(int).astype(str) + "h", (b.dur // 60).fillna(0).astype(int).astype(str) + "m")
G = {k: (g.ts.values, g.mid.values, g.spot.values) for k, g in F.groupby(["start", "series"])}
def at(k, t, w=15000):
    g = G.get(k)
    if g is None: return np.nan, np.nan
    i = np.searchsorted(g[0], t)
    if i >= len(g[0]) or g[0][i] - t > w: return np.nan, np.nan
    return g[1][i], g[2][i]
for m in mins:
    r = [at((s, z), t + m * 60000) for s, z, t in zip(b.start, b.ser, b.ts)]
    mid = np.array([x[0] for x in r]); b[f"m{m:g}"] = 100 * (np.where(b["yes"] == True, mid, 1 - mid) - b.px - b.fee / b.sh)
b["m0"] = [100 * ((x if u else 1 - x) - p - f / s) for (x, _), u, p, f, s in zip([at((s, z), t - 0, 15000) for s, z, t in zip(b.start, b.ser, b.ts)], b["yes"] == True, b.px, b.fee, b.sh)]
b.to_pickle(O + "/later.pkl")
cols = ["m0"] + [f"m{m:g}" for m in mins]; out = []
for bot, g in b.groupby("bot"):
    row = dict(bot=bot, buys=len(g), windows=g.start.nunique())
    for c in cols:
        w = g[g[c].notna()].groupby("start")[c].mean(); row[c.replace("m", "+", 1) + "m"] = f"{w.mean():+5.1f} ({w.mean()/(w.std()/np.sqrt(len(w))):+4.1f})" if len(w) > 2 else ""
    y = g[g.win.notna()]
    if not len(y): continue
    w = (100 * ((y.win == True).astype(float) - y.px - y.fee / y.sh)).groupby(y.start).mean(); row["end"] = f"{w.mean():+5.1f} ({w.mean()/(w.std()/np.sqrt(len(w))):+4.1f})"
    out.append(row)
pd.set_option("display.width", 250); print("cents a share after minutes (t by window)"); print(pd.DataFrame(out).to_string(index=False))

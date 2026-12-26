"""Who wins when the others lose.  python cross.py OUTDIR [hours per block]
Hourly result of every bot (slow, far, rewards, tweets: cash + open shares; fast bots: finished trades), then the worst and the best blocks."""
import sys, numpy as np, pandas as pd, time
O = sys.argv[1]; H = float(sys.argv[2]) if len(sys.argv) > 2 else 1; P = pd.read_pickle(O + "/pos.pkl"); R, V = pd.read_pickle(O + "/runs.pkl"); S = int(H * 3600)
col = {}
for s, bots in V.items():
    for b, x in bots.items():
        a = np.array([(t / 1000, c + (v or 0)) for t, c, v, _ in x]); a = a[np.argsort(a[:, 0])]
        col[s, b] = pd.Series(a[:, 1], index=(a[:, 0] // S * S).astype(int)).groupby(level=0).last()
F = P[(P.svc == "fast") & ~P.open].copy(); F["h"] = (np.where(F.tend.notna(), F.tend, F.t1) / 1000 // S * S)
for b, g in F.dropna(subset=["h"]).groupby("bot"): col["fast", b] = 1000 + g.groupby(g.h.astype(int)).pnl.sum().cumsum()
E = pd.DataFrame(col).sort_index(); idx = np.arange(E.index.min(), E.index.max() + S, S); E = E.reindex(idx).ffill(); D = E.diff().where(E.shift().notna()).fillna(0)
D.to_pickle(O + f"/hourly{H:g}.pkl"); hm = lambda t: time.strftime("%a %d %H:%M", time.gmtime(t - 5 * 3600))
fam = lambda k: {"fast": "g" if k[1][0] == "g" else "h" if k[1][0] == "h" else "a,c,f,l,s"}.get(k[0], k[0])
G = D.T.groupby([fam(k) for k in D.columns]).sum().T
print("sum by family", G.sum().round().to_dict()); print("correlation of the families by block"); print(G.corr().round(2).to_string())
allv = D.sum(axis=1)
for name, o in (("worst", allv.sort_values().index[:12]), ("best", allv.sort_values(ascending=False).index[:8])):
    print(f"\n{name} blocks (New York time)")
    for t in o:
        x = D.loc[t].sort_values(); w = ", ".join(f"{b} {v:+.0f}" for (s, b), v in x[::-1][:6].items() if v > 2); l = ", ".join(f"{b} {v:+.0f}" for (s, b), v in x[:7].items() if v < -2)
        print(f"{hm(t)} all {allv[t]:+6.0f} | {' '.join(f'{k} {v:+.0f}' for k, v in G.loc[t].items() if abs(v) > 1):60} | won: {w} | lost: {l}")

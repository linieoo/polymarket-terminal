"""One line per bot: result, how many independent bets, how much hangs on the best and the worst few.  python perbot.py OUTDIR [svc]"""
import sys, numpy as np, pandas as pd, re
O = sys.argv[1]; only = sys.argv[2:] 
P = pd.read_pickle(O + "/pos.pkl")
def endof(p):
    if p.end == p.end and p.end: return int(p.end)
    m = re.search(r"-(\d+)([mh])-(\d{10})$", p.slug if isinstance(p.slug, str) else "")
    if m: return int(m[3]) + int(m[1]) * (60 if m[2] == "m" else 3600)
    return int((p.tend if p.tend == p.tend and p.tend else p.t0) // 1000 // 300 * 300)
P["e"] = [endof(p) for p in P.itertuples()]
def line(b, g):
    g = g[~g.open]; ev = g.groupby("e").pnl.sum(); n = len(ev)
    if n < 2: return None
    s = ev.sort_values(); t = ev.sum() / np.sqrt((ev ** 2).sum()) if (ev ** 2).sum() else 0
    st = g.cost.sum() + g.fee.sum()
    return dict(bot=b, pos=len(g), buys=int(g.n.sum()), ends=n, up=f"{(ev > 0).mean():.0%}", stake=round(st), pnl=round(ev.sum(), 1), pct=round(100 * ev.sum() / st, 1) if st else 0, t=round(t, 1), best3=round(s[-3:].sum(), 1), worst3=round(s[:3].sum(), 1), without=round(s[3:-3].sum(), 1) if n > 6 else None, held=round((g.sh * g.win.astype(float) - g.cost - g.fee)[g.win.notna()].sum(), 1), fees=round(g.fee.sum() + g.get("sfee", pd.Series(0, g.index)).fillna(0).sum(), 1))
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
for s, g in P.groupby("svc"):
    if only and s not in only: continue
    r = [line(b, x) for b, x in g.groupby("bot")]; print("==", s); print(pd.DataFrame([x for x in r if x]).sort_values("pnl", ascending=False).to_string(index=False))

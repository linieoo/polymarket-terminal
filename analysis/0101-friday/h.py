"""The hourly bots since 30 Dec 7:06 AM NY without what fell into the stop: windows, dollars, the result without Bitcoin's own move (plain: from the look before the buy; strict: from the look 10 s after), by gap and minutes left."""
import numpy as np, pandas as pd
P=pd.read_pickle("out/pos.pkl"); B=pd.read_pickle("out/buys.pkl"); A=pd.read_pickle("out/hb-1h.pkl").dropna(subset=["win"]).sort_values(["start","ts"]); G={s:g for s,g in A.groupby("start")}
HB="h3b h9 h10 h11 h6 h2 h12 h13".split(); k=["run","bot","asset"]
p=P[(P.svc=="fast")&P.bot.isin(HB)].copy(); p["T"]=p.slug.str.rsplit("-",n=1).str[1].astype(float)
print("open when the run stopped (given back at cost):",p[p.open][["run","bot","slug","cost"]].to_string() if p.open.any() else "none")
p=p[~p.open]; b=B[(B.svc=="fast")&B.bot.isin(HB)].merge(p[k+["win","T","yes"]],on=k)
R=[]
for r in b.itertuples():
    g=G.get(int(r.T)); 
    if g is None: continue
    t=g.ts.values; i=np.searchsorted(t,r.ts)
    if i==0 or i>=len(g) or t[i]-r.ts>15000 or r.ts-t[i-1]>15000: continue
    a,c=g.iloc[i-1],g.iloc[i]; s=1 if r.yes else -1; e=g.iloc[-1].h; raw=float(r.win)-r.px-r.fee/r.sh; f=a.fu if r.yes else 1-a.fu
    R.append((r.run,r.bot,int(r.T),r.ts,(r.T+3600-r.ts/1000)/60,r.px,r.sh,f-r.px-.01*r.px*(1-r.px),raw,raw-s*(e-a.h),raw-s*(e-c.h),r.px*r.sh))
D=pd.DataFrame(R,columns="run bot T ts left px sh gap raw hb ha usd".split()); D.to_pickle("out/h.pkl")
W=A.start.nunique(); print("hours seen",W)
for x in HB:
    q=p[p.bot==x]; d=D[D.bot==x]
    if not len(q): print(x,"no bets"); continue
    w=q.groupby("T").pnl.sum(); z=d.assign(P=d.hb*d.sh,S=d.ha*d.sh,R=d.raw*d.sh).groupby("T")[["R","P","S","usd"]].sum(); tt=lambda v:v.sum()/(v.std()*len(v)**.5) if len(v)>2 else 0
    print(f"{x:4} {len(w):3d} windows won {100*(w>0).mean():.0f}% stake ${q.cost.sum():6.0f} result {w.sum():+7.0f} ({100*w.sum()/q.cost.sum():+.1f}%) | without BTC's move plain {z.P.sum():+6.0f} ({100*z.P.sum()/z.usd.sum():+.1f}%, t {tt(z.P):+.1f}) strict {z.S.sum():+6.0f} ({100*z.S.sum()/z.usd.sum():+.1f}%, t {tt(z.S):+.1f}) | buys matched {len(d)}/{len(b[b.bot==x])}")
for x in ("h3b","h9","h10","h11","h6"):
    d=D[D.bot==x]; print("==",x)
    for name,col,cuts in (("gap c","gap",[-.5,.02,.03,.05,.07,.5]),("min left","left",[0,20,30,40,45,51])):
        for c,g in d.groupby(pd.cut(d[col],cuts),observed=True): print(f"   {name} {c}: {g['T'].nunique():3d} windows {len(g):3d} buys, usually ${g.usd.median():4.0f} | raw {100*np.average(g.raw,weights=g.sh):+5.1f}c plain {100*np.average(g.hb,weights=g.sh):+5.1f}c strict {100*np.average(g.ha,weights=g.sh):+5.1f}c")
for x in ("h9","h12","h13"): print(x, p[(p.bot==x)&(p.run>="20261231-23")][["run","slug","yes","sh","cost","win","pnl"]].round(2).to_string(index=False) if len(p[(p.bot==x)&(p.run>="20261231-23")]) else "nothing")

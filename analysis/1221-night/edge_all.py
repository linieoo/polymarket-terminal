"""All real taker trades 17-21 Dec: does the model's edge at the price they really paid turn into money?"""
import sys; sys.path.insert(0,"/home/user/audit/work"); import numpy as np, pandas as pd, fair01
T=pd.read_pickle("/tmp/wm_T.pkl"); T=T[T.ser=="5m"].reset_index(drop=True); pmv={d:np.full(len(T),np.nan) for d in (-1,0,1)}; zz=np.full(len(T),np.nan)
for st,g in T.groupby("start"):
    if st not in fair01.O5.index: continue
    f=fair01.fair(st,st+1,st+298)
    if f is None: continue
    tg,p,z,sd,lead=f
    for d in pmv:
        i=np.clip(((g.ts.values*1000+d*1000-tg[0])//100).astype(int),0,len(tg)-1); pmv[d][g.index.values]=np.where(g.up.values,p[i],1-p[i])
    i=np.clip(((g.ts.values*1000-tg[0])//100).astype(int),0,len(tg)-1); zz[g.index.values]=np.where(g.up.values,z[i],-z[i])
fee=.05*T.pb*(1-T.pb); T["pm"]=pmv[0]; T["edge"]=pmv[0]-T.pb-fee; T["edge_m"]=np.minimum(np.minimum(pmv[-1],pmv[0]),pmv[1])-T.pb-fee; T["z"]=zz
T=T[T.edge.notna()&T.left.between(3,298)]; T.to_pickle("/tmp/edge_T.pkl")
def tab(q,by,nm):
    print(nm); r=[]
    for k,g in q.groupby(by,observed=True):
        w=g["size"]; c=g.groupby("start").apply(lambda v:(v.win*v["size"]).sum(),include_groups=False); r.append((k,len(g),g.start.nunique(),round(g.usd.sum()),*(round(100*np.nansum(g[m]*w)/np.nansum(w*g[m].notna()),2) for m in ("edge","mo2","mo5","mo15","win")),round((g.win*w).sum()),round(c.mean()/c.std()*len(c)**.5,1)))
    print(pd.DataFrame(r,columns=["bin","n","win","usd","edge","mo2","mo5","mo15","final","pnl$","t"]).to_string(index=False))
B=[-1,-.1,-.05,-.03,-.01,.01,.03,.05,.1,.2,1]
tab(T,pd.cut(T.edge,B),"edge at the second of the trade, c/share, share-weighted")
tab(T,pd.cut(T.edge_m,B),"edge = the lowest of the second before, during and after")
m=T[T.edge_m>=.03]; tab(m,pd.cut(m.left,[0,20,60,120,180,240,300]),"edge_m >= 3c by seconds left"); tab(m,pd.cut(m.pb,[0,.1,.2,.35,.5,.65,.8,.9,1]),"edge_m >= 3c by price"); tab(m,pd.to_datetime(m.start,unit="s").dt.strftime("%d"),"edge_m >= 3c by day")

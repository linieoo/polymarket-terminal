from follow import *
a0,a1=dt.date(2026,10,31),dt.date(2026,12,17); S=skill(T,a0,a1); good=S[(S.days>=10)&(S.t>=2.5)&(S.roi>=4)]; N=skill(T,dt.date(2026,12,18),dt.date(2026,12,26))
X=T[T.wallet.isin(good.index)&(T.c>.03)&(T.c<.97)&(T.cost>=2)].copy(); R=pd.read_pickle("reports.pkl"); G={s:np.sort(g.t.values) for s,g in R.groupby("st")}
st=X.city.astype(str).map(CITY); X["dm"]=np.nan
for s,i in X.groupby(st).groups.items():
    if s in G: g=G[s]; t=X.loc[i,"ts"].values; j=np.searchsorted(g,t,side="right")-1; X.loc[i,"dm"]=(t-g[np.maximum(j,0)])/60
X["mod"]=(X.ts//60)%60; rows=[]
for w,x in X.groupby("wallet"):
    if len(x)<30: continue
    m=np.bincount(x["mod"],minlength=60); top5=np.convolve(np.r_[m,m[:4]],np.ones(5),"valid").max()/len(x); s=S.loc[w]; n=N.loc[w] if w in N.index else None
    rows.append((w,int(s.days),int(s.n),s.r,s.roi,s.t,0 if n is None else int(n.n),np.nan if n is None else n.r,np.nan if n is None else n.roi,(x.kind=="lowe").mean(),(x.h<0).mean(),x.h.median(),x.bet.mean(),x.buy.mean(),x.c.median(),top5,(x.dm<=4).mean(),x.cost.median(),x.city.astype(str).nunique()))
Q=pd.DataFrame(rows,columns="wallet days n r roi t n2 r2 roi2 low pre h yes buy c top5min aftermetar usd cities".split()).sort_values("r",ascending=False); print(len(Q)); print(Q.head(70).round(2).to_string())
g=Q[Q.n2>0]; print("in the last 9 days: up",(g.r2>0).sum(),"of",len(g),"sum",round(g.r2.sum()))

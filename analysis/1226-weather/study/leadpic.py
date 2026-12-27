"""the chart of the doc: both prices around a jump of Kalshi's chance (10c or more in half an hour), in cents from Polymarket's price half an hour before, and where the results end"""
import sys; J=.1; sys.argv=["x","high","all","KLGA,KORD,KDAL"]
from kalmove import *
t=X.t.values.astype("int64"); ev=X.ev.values; st=np.flatnonzero(np.r_[True,ev[1:]!=ev[:-1]]); en=np.r_[st[1:],len(ev)]; TAU=np.arange(-60,185,5); W=X.w.values.astype(int); Ks,Qs,res,day=[],[],[],[]
for a,b in zip(st,en):
    idx={x:i for i,x in enumerate(t[a:b])}; last=np.full((11,2),-1e18)
    for i in range(a,b):
        j=idx.get(t[i]-1800)
        if j is None or not -11<=X.h.values[i]<17: continue
        d=P[i]-P[a+j]
        for m in np.flatnonzero(np.abs(d)>=J):
            s=int(d[m]>0)
            if t[i]-last[m,s]<4*3600: continue
            last[m,s]=t[i]; sg=1 if s else -1; base=q[a+j,m]; row=[idx.get(t[i]+u*60) for u in TAU]
            Ks.append([np.nan if r is None else sg*(P[a+r,m]-base) for r in row]); Qs.append([np.nan if r is None else sg*(q[a+r,m]-base) for r in row]); res.append(sg*(float(W[i]==m)-base)); day.append(str(X.d.values[i]))
Ks,Qs,res=100*np.array(Ks),100*np.array(Qs),100*np.array(res); ok=np.isfinite(Ks).all(1)&np.isfinite(Qs).all(1)
print(len(res),"jumps,",ok.sum(),"with the whole path,",len(set(day)),"days; result",res.mean().round(1),"| of those with the whole path",res[ok].mean().round(1))
z=pd.Series(res).groupby(pd.Series(day)).sum(); print("t of the result against the price before",round(res.mean()/(np.sqrt((z**2).sum())/len(res)),1))
print(",".join("{t:%d,k:%.1f,p:%.1f}"%(u,Ks[ok][:,i].mean(),Qs[ok][:,i].mean()) for i,u in enumerate(TAU) if u%10==0))

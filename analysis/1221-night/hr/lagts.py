"""How late is a trade's time stamp? The Bitcoin price (seconds before the stamp) that explains the paid price best, before and after the new exchange."""
import sys; sys.path[:0]=["/home/user/audit/hr","/home/user/audit/slow","/home/user/audit/scripts"]; import numpy as np, pandas as pd, slowall, mid4, warnings; warnings.filterwarnings("ignore")
A=pd.read_pickle("M4.pkl").reset_index(drop=True); X=slowall.Spot("btc"); T=A[(A.kind=="1h")&(A.coin=="btc")&(A.left>600)&(A.left<3300)].sort_values("ts").reset_index(drop=True); Q=mid4.lead("btc"); F=Q.F; cs=np.r_[0,np.cumsum(X.x)]; j=(T.start.values-X.s0).astype(int); lk=np.log((cs[j]-cs[j-60])/60); t=T.ts.values.astype(float); ii=np.minimum(F.idx(t),len(Q.L)-1); h=np.maximum((T.end.values-40.-t)/60,1/3); vv=np.sqrt(Q.var(ii,h)); l0=T.left.values/60; qu=np.where(T.buyup,T.q,1-T.q); nex=1797260400
# differences between consecutive trades of a window 3-60 s apart: change of the paid price against the change of the fair price
same=(T.start.values[1:]==T.start.values[:-1])&(np.diff(t)>=3)&(np.diff(t)<=60)&(np.abs(np.diff(qu))<.25)
for nm,k in (("before 14 Dec 15:00 UTC",t<nex),("after",t>=nex)):
    o=[]
    for lag in range(-1,13):
        z=(np.log(X(t-lag))-lk)/vv; p=np.where(z>=0,Q.chance(np.abs(z),60,l0),1-Q.chance(np.abs(z),60,l0)); m=same&k[1:]; o.append((lag,round(float(np.corrcoef(np.diff(p)[m],np.diff(qu)[m])[0,1]),4),round(float((qu-p)[k].std()),4)))
    print(nm,int((same&k[1:]).sum()),"pairs; (seconds before the stamp, correlation of changes, sd of paid minus fair):",o)

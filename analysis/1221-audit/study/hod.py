"""Do the safe rule's wrong windows cluster at certain hours? Prices only, all 1,993 windows of 14-21 Dec; then the banded rule at shown asks 17-21 Dec."""
import numpy as np, pandas as pd, time
R=pd.read_pickle("/home/user/audit/work/R.pkl"); R=R[(R.len==300)&R.agree&R.left.between(10,240)].sort_values(["start","left"],ascending=[True,False])
R["wrong"]=(R.zv>0)!=R.up.astype(bool); R["h"]=(R.start%86400)/3600
for z in (1.5,1.75,2.0):
    X=R[R.zv.abs()>=z].drop_duplicates("start"); hh=X.h.astype(int); t=X.groupby(hh).wrong.agg(["sum","size"])
    print(f"z>={z}: wrong {int(X.wrong.sum())}/{len(X)}; by UTC hour:"," ".join(f"{h}:{int(a)}/{b}" for h,(a,b) in zip(t.index,t.values)))
    for nm,m in (("13:30-15:30 UTC",X.h.between(13.5,15.4999)),("14:00-15:00 UTC",X.h.between(14,14.9999)),("14:15-15:00",X.h.between(14.25,14.9999)),("rest",~X.h.between(13.5,15.4999))): print(f"   {nm}: {int(X.wrong[m].sum())}/{m.sum()} = {100*X.wrong[m].mean():.2f}%")
    L=X[X.wrong]; print("   ",", ".join(time.strftime("%a %d %H:%M",time.gmtime(s)) for s in L.start))
wk=pd.to_datetime(R.start,unit="s").dt.dayofweek>=5
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); f=F[(F.ts-F.exch_ts<=300)&F.agree].sort_values("ts"); m=np.zeros(len(f),bool)
for lo,hi,z in ((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2)): m|=((f.askd>lo+1e-9)&(f.askd<=hi+1e-9)&(f.z>=z)).values
X=f[m&f.secs_left.between(10,240).values].drop_duplicates("start"); X["h"]=(X.start%86400)/3600; X["r"]=X.won/X.askd-1-.05*(1-X.askd)
L=X[X.won==0]; print("banded rule losers:",", ".join(time.strftime("%a %d %H:%M",time.gmtime(s)) for s in L.start))
for nm,k in (("13:30-15:30",X.h.between(13.5,15.4999)),("14-15",X.h.between(14,14.9999)),("rest",~X.h.between(13.5,15.4999))): print(f"  {nm}: {k.sum()} buys, wrong {int((X.won[k]==0).sum())} = {100*(X.won[k]==0).mean():.1f}%, {100*X.r[k].mean():+.2f}%/buy")

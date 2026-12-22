"""Taker skill by markout: what is the bought share worth 5-60 s later (book mid), after the fee; does it persist; can it be copied after 3-10 s"""
import numpy as np, pandas as pd, time
t0=time.time(); X=pd.read_pickle("/tmp/feat_all.pkl")[["ts","exch_ts","start","series","secs_left","b1p","a1p"]].dropna(subset=["b1p","a1p"])
X=X[(X.ts-X.exch_ts<1500)]; X["mid"]=(X.b1p+X.a1p)/2; X["ser"]=X.series.astype(str)+"m"; X=X.sort_values("ts")
T=pd.read_pickle("/home/user/audit/work/T.pkl"); T=T[["ts","recv_ms","start","ser","outcome","side","pb","wb","size","wallet","left","slug"]].copy(); T["t"]=T.ts.astype("int64")*1000+500; T["up"]=((T.outcome=="Up")==(T.side.str[0]=="B"))
have=set(zip(X.start,X.ser)); print("rows",len(X),"trades",len(T)); T=T.sort_values("t")
def book(delay):
    q=T[["start","ser"]].copy(); q["t"]=T.t+delay; q["i"]=np.arange(len(T)); q=q.sort_values("t")
    m=pd.merge_asof(q,X[["ts","start","ser","mid","b1p","a1p"]].rename(columns={"ts":"bt"}),left_on="t",right_on="bt",by=["start","ser"],direction="nearest",tolerance=1500).sort_values("i")
    return m.mid.values,m.b1p.values,m.a1p.values
up=T.up.values; pb=T.pb.values; fee=.05*pb*(1-pb); out={}
for h in (2,5,15,30,60):
    mid,b,a=book(h*1000); v=np.where(up,mid,1-mid); out[f"mo{h}"]=v-pb-fee
for c in (3,5,10):
    mid,b,a=book(c*1000); ask=np.where(up,a,1-b); out[f"ask{c}"]=ask
for k,v in out.items(): T[k]=v
T["win"]=T.wb-pb-fee; T["usd"]=pb*T["size"]; T.to_pickle("/tmp/wm_T.pkl"); print("ok",round(time.time()-t0,1),"s"); print(T[["mo2","mo5","mo15","mo30","mo60","win"]].describe().round(4).to_string())
for lo,hi in ((0,.1),(.1,.3),(.3,.5),(.5,.7),(.7,.9),(.9,1)):
    q=T[(T.pb>lo)&(T.pb<=hi)]; print(lo,hi,len(q),"share-weighted c:",{k:round(100*np.nansum(q[k]*q["size"])/np.nansum(q["size"]*q[k].notna()),2) for k in ("mo2","mo5","mo15","mo30","win")})

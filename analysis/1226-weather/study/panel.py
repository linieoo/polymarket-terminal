from base import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev")
H=np.array([-42,-36,-30,-27,-24,-21,-18,-15,-12,-9,-6,-3,0,2,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,20,22])
P=[]
for i in range(8):
    P.append(pd.read_csv(io.BytesIO(Z(f"wx-prices-{i}.csv.zst")),dtype=dict(ev="int32",mk="int8",min="int32",p="float32")))
P=pd.concat(P,ignore_index=True); P["ts"]=P["min"].astype("int64")*60; P["p"]/=1000; print(len(P),"price points"); 
P=P.sort_values(["ev","mk","ts"]).reset_index(drop=True); P[["ev","mk","ts","p"]].to_pickle("prices.pkl")
ne=len(E); X=np.full((ne,11,len(H)),np.nan,"float32"); AGE=np.full((ne,11,len(H)),np.nan,"float32")
key=P.ev.values*16+P.mk.values; st=np.searchsorted(key,np.arange(ne*16)); en=np.searchsorted(key,np.arange(ne*16),side="right")
ts=P.ts.values; pv=P.p.values
for e in range(ne):
    if e not in meta.index: continue
    t0=meta.t0[e]; q=t0+(H*3600).astype("int64")
    for m in range(11):
        a,b=st[e*16+m],en[e*16+m]
        if a==b: continue
        j=np.searchsorted(ts[a:b],q,side="right")-1; ok=j>=0; X[e,m,ok]=pv[a:b][j[ok]]; AGE[e,m,ok]=(q[ok]-ts[a:b][j[ok]])/60
np.savez_compressed("panel.npz",X=X,AGE=AGE,H=H)
s=np.nansum(X,1); n=(~np.isnan(X)).sum(1); print("events with prices",(n[:,12]>0).sum()); 
for k,h in enumerate(H): 
    z=n[:,k]==11; print(h,"events",z.sum(),"sum of prices median %.3f 10%%-90%% %.3f-%.3f"%(np.median(s[z,k]),*np.percentile(s[z,k],[10,90])) if z.sum() else "")

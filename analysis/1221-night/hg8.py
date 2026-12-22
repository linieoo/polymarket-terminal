"""Independent days (14-17 Dec): the same map of late favourites, hedged; then both periods together."""
import sys; sys.path[:0]=["/tmp","/home/user/audit/work"]; import numpy as np, pandas as pd, fair01, hg6
T=pd.read_pickle("/tmp/p0raw.pkl"); T["left"]=T.start+300-T.ts; T=T[T.left.between(5,280)&(T.p>=.6)&(T.start<1797530400)&T.start.isin(fair01.O5.index)].reset_index(drop=True); T["up"]=T.up_buy==1; T["pb"]=T.p; z=np.full(len(T),np.nan); pm=np.full(len(T),np.nan)
for s,ix in T.groupby("start").indices.items():
    f=fair01.fair(int(s),int(s)+1,int(s)+298)
    if f is None: continue
    tg,p,zz,sd,lead=f; k=np.clip((T.ts.values[ix]*1000-tg[0])//100,0,len(tg)-1).astype(int); u=T.up.values[ix]; z[ix]=np.where(u,zz[k],-zz[k]); pm[ix]=np.where(u,p[k],1-p[k])
T["z"]=z; T["pm"]=pm; fee=.05*T.pb*(1-T.pb); T["edge"]=T.pm-T.pb-fee; fin=T.start.map(fair01.O5.final)>=T.start.map(fair01.O5.k); T["win"]=(fin==T.up).astype(float)-T.pb-fee; T=T[(T.z>.5)&(T.z<40)].reset_index(drop=True); T["w"]=np.minimum(T["size"],500/T.pb); T["hr"]=T.win-hg6.add(T,(T.ts.values*1000+1000).astype(np.int64),T.up.values); T=T[np.isfinite(T.hr)]; T.to_pickle("/tmp/hg8.pkl"); print("P0 trades",len(T),"windows",T.start.nunique(),"sd",T.hr.std().round(3))
B=[.6,.7,.8,.85,.9,.95,.98,.99]
for a,b in ((.5,1),(1,1.25),(1.25,1.5),(1.5,1.75),(1.75,2),(2,2.5)): X=T[T.z.between(a,b)&(T.pb<=.99)]; hg6.tab(X,pd.cut(X.pb,B),f"14-17 Dec, z {a}-{b}")

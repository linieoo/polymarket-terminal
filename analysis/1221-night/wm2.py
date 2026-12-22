import numpy as np, pandas as pd, time
t0=time.time(); X=pd.read_pickle("/tmp/feat_all.pkl")[["ts","exch_ts","start","series","secs_left","b1p","a1p"]]
b,a=X.b1p.values,X.a1p.values; mid=np.where(~np.isnan(a)&~np.isnan(b),(a+b)/2,np.where(np.isnan(a)&(b>=.9),(b+1)/2,np.where(np.isnan(b)&(a<=.1),a/2,np.nan))); X["mid"]=mid; X=X[X.mid.notna()]
X["ser"]=X.series.astype(str)+"m"; X=X.sort_values("ts"); T=pd.read_pickle("/tmp/wm_T.pkl"); up=T.up.values; pb=T.pb.values; fee=.05*pb*(1-pb); T["end"]=T.start+np.where(T.ser=="5m",300,900)
for h in (2,5,15,30,60):
    q=T[["start","ser"]].copy(); q["t"]=T.t+h*1000; q["i"]=np.arange(len(T)); q=q.sort_values("t")
    m=pd.merge_asof(q,X[["ts","start","ser","mid"]].rename(columns={"ts":"bt"}),left_on="t",right_on="bt",by=["start","ser"],direction="nearest",tolerance=2500).sort_values("i").mid.values
    v=np.where(up,m,1-m); past=(T.t+h*1000>=T.end*1000-1000).values; v=np.where(past,T.wb,v); T[f"mo{h}"]=v-pb-fee
print("covered",{h:round(T[f"mo{h}"].notna().mean(),3) for h in (2,5,15,30,60)})
for lo,hi in ((0,.1),(.1,.3),(.3,.5),(.5,.7),(.7,.9),(.9,1)):
    q=T[(T.pb>lo)&(T.pb<=hi)]; print(lo,hi,len(q),"c/share:",{k:round(100*np.nansum(q[k]*q["size"])/np.nansum(q["size"]*q[k].notna()),2) for k in ("mo2","mo5","mo15","mo30","mo60","win")})
T.to_pickle("/tmp/wm_T.pkl")
K=["mo2","mo5","mo15","mo30","mo60","win"]
for k in K: T["u_"+k]=T[k]*T["size"]
T["half"]=np.where(T.start<1797670800,1,2)
W=T.groupby(["wallet","half","start","ser"])[["u_"+k for k in K]+["usd"]].sum().reset_index(); W["nT"]=T.groupby(["wallet","half","start","ser"]).size().values
G=W.groupby(["wallet","half"]); A=G[["u_"+k for k in K]+["usd","nT"]].sum(); A["nw"]=G.size()
for k in K: A["t_"+k]=(G["u_"+k].mean()/G["u_"+k].std()*np.sqrt(A.nw)); A["r_"+k]=100*A["u_"+k]/A.usd
P=A.unstack("half"); ok=(P.nw[1]>=20)&(P.nw[2]>=20); Q=P[ok]; print("wallets with 20+ windows in both halves",len(Q))
for k in K: print(k,"rank corr of return P1 vs P2 %.2f, of t %.2f"%(Q["r_"+k][1].corr(Q["r_"+k][2],method="spearman"),Q["t_"+k][1].corr(Q["t_"+k][2],method="spearman")))
A.to_pickle("/tmp/wm_A.pkl"); print(round(time.time()-t0,1),"s")
for k in ("mo5","mo15","mo30"):
    s=Q[(Q["t_"+k][1]>2)&(Q["t_"+k][2]>1)]; print("==",k,"good in both halves:",len(s),"; their real result: P1 %.0f, P2 %.0f $"%(s.u_win[1].sum(),s.u_win[2].sum()))

"""Real takers' prices for the favourite against the calibrated chance, by z and seconds left (z known 1.2 s before the trade)."""
import sys,pickle; sys.path.insert(0,"/home/user/audit/work"); import numpy as np, pandas as pd, fair01
T=pd.read_pickle("/tmp/wm_T.pkl"); T=T[T.ser=="5m"].reset_index(drop=True); n=len(T); z1=np.full(n,np.nan); z3=np.full(n,np.nan)
for st,g in T.groupby("start"):
    if st not in fair01.O5.index: continue
    f=fair01.fair(st,st+1,st+298)
    if f is None: continue
    tg,p,z,sd,lead=f; ix=g.index.values; s=np.where(g.up.values,1.,-1.)
    for d,o in ((1200,z1),(3200,z3)): i=((g.ts.values*1000-d-tg[0])//100).astype(int); q=np.where((i>=0)&(i<len(tg)),z[np.clip(i,0,len(tg)-1)],np.nan); o[ix]=q*s
T["z1"]=z1; T["z3"]=z3; T=T[T.left.between(8,290)&T.z1.notna()]; mu,sd,co,ic=pickle.load(open("/home/user/audit/d/pcal.pkl","rb"))
def lp(z): th=np.arctan(z/np.sqrt(3)); p=.5-(th+np.sin(th)*np.cos(th)*(1+2/3*np.cos(th)**2))/np.pi; p=np.clip(p,1e-6,.5); return np.log(p/(1-p))
def F(z,L):
    a=lp(z); u=np.log(L/60.); z2=np.minimum(z,6); return np.stack([a,a*u,a*u*u,z2,z2*u,z2*z2,u,u*u,np.maximum(0,60-L)/60,z2*np.maximum(0,60-L)/60],-1)
def pw(z,L): return 1/(1+np.exp(-(((F(np.asarray(z,float),np.asarray(L,float))-mu)/sd)@co+ic)))
T["pc"]=1-pw(np.abs(T.z1.values),np.clip(T.left.values,10,240)); T["pc"]=np.where(T.z1>0,T.pc,1-T.pc); T["fee"]=.05*T.pb*(1-T.pb); T["ec"]=T.pc-T.pb-T.fee; T["ret"]=T.win-T.pb-T.fee; T.to_pickle("/tmp/pv_T.pkl")
X=T[(T.z1>0)&(T.pb<.995)]
def f(v):
    w=v["size"]; c=(v.ret*w).groupby(v.start).sum(); return pd.Series(dict(win=v.start.nunique(),k=v.usd.sum()/1e3,paid=np.average(v.pb,weights=w),pcal=np.average(v.pc,weights=w),won=np.average(v.win,weights=w),ec=100*np.average(v.ec,weights=w),ret=100*np.average(v.ret,weights=w),t=c.mean()/c.std()*len(c)**.5))
print(X.groupby([pd.cut(X.left,[8,20,35,60,120,240]),pd.cut(X.z1,[0,.5,.75,1,1.25,1.5,1.75,2,2.5,3,5])],observed=True).apply(f,include_groups=False).round(3).to_string())

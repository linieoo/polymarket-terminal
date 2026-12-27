"""learn from fifteen months on which kind of day the corrected forecast is wrong (clouds, wind, moisture, run to run change), airport by airport; every forecast from earlier days only.  mosfit.py -> mospred.pkl"""
import sys, warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, datetime as dt, time, lightgbm as lgb
from mosdata import SV, H0, HN, HT, st
z=np.load("mos.npz"); X,O,M=z["X"],z["O"],[str(m) for m in z["M"]]; D=pd.read_pickle("mosday.pkl"); K={k:i for i,k in enumerate(SV)}; ND=HN//24
def ew_bias(x,half=15.,n0=4.,lag=2):
    """x: station x hours forecast -> correction for every hour from the same hour of the days up to `lag` days before"""
    e=(O-x).reshape(len(st),ND,24); q=.5**(1/half); s=np.zeros((len(st),24)); w=s.copy(); out=np.zeros_like(e)
    for d in range(ND):
        k=d-lag
        if k>=0: f=np.isfinite(e[:,k]); s=q*s+np.where(f,e[:,k],0); w=q*w+f
        out[:,d]=s/(w+n0)
    return out.reshape(len(st),HN)
def build():
    T1=np.stack([X[m,:,K["t1"]]+ew_bias(X[m,:,K["t1"]]) for m in range(len(M))]); T2=np.stack([X[m,:,K["t2"]]+ew_bias(X[m,:,K["t2"]],lag=3) for m in range(len(M))]); T1=T2; n=np.isfinite(T1).sum(0); base=np.where(n>0,np.nansum(T1,0)/np.maximum(n,1),np.nan)
    aux={k:np.nanmean(X[:,:,K[k]],0) for k in ("td","cc","ws","p","rr","sw")}; aux={k:np.full_like(v,np.nan) for k,v in aux.items()}; wd=np.deg2rad(X[:,:,K["wd"]]); ws=X[:,:,K["ws"]]; 
    R=[]; mean=lambda x:np.nanmean(x) if np.isfinite(x).any() else np.nan
    for si,d,a,b,mx,mn in D[["si","d","a","b","mx","mn"]].itertuples(index=False):
        j0=int(-(-(a-H0)//3600)); j1=int((b-1-H0)//3600); 
        if j0<12 or j1+1>HN: continue
        c=base[si,j0:j1+1]
        if np.isfinite(c).sum()<len(c)-1: continue
        for low in (0,1):
            f=np.nanargmin if low else np.nanargmax; g=np.nanmin if low else np.nanmax; h=int(f(c)); fx=float(c[h]); j=j0+h; q=slice(max(j-2,0),min(j+2,HN)); before=slice(max(j-9,0),j+1); r=dict(si=si,d=d,low=low,y=mn if low else mx,fx=fx,hx=h+(j0*3600+H0-a)/3600.,rng=float(np.nanmax(c)-np.nanmin(c)),trend=float(c[-1]-c[0]),eve=float(base[si,j0-4]-fx) if np.isfinite(base[si,j0-4]) else np.nan)
            r["second"]=float(np.sort(c[:8])[0]-np.sort(c[-5:])[0]) if low else np.nan        # is the end of the day colder than its morning?
            for m in range(len(M)):
                t=T1[m,si,j0:j1+1]; r[f"m{m}"]=float(g(t)-fx) if np.isfinite(t).any() else np.nan; u=T2[m,si,j0:j1+1]; r[f"o{m}"]=float(g(u)-fx) if np.isfinite(u).any() else np.nan
            for k,x in aux.items(): r[k+"_x"]=mean(x[si,q]); r[k+"_b"]=mean(x[si,before]) if k!="rr" else np.nansum(x[si,before])
            r["dep"]=fx-r["td_x"]; r["cc_day"]=mean(aux["cc"][si,j0:j1+1]); r["dp"]=r["p_x"]-mean(aux["p"][si,max(j-24,0):max(j-20,1)]); y=(d-dt.date(2026,1,1)).days*2*np.pi/365.25; r["s1"],r["c1"]=np.sin(y),np.cos(y); R.append(r)
    R=pd.DataFrame(R); R["di"]=[(x-dt.date(2025,10,1)).days for x in R.d]; R["e"]=R.y-R.fx
    # the airport's own recent errors of the daily value, from days up to two days before
    for half,nm in ((4.,"e4"),(12.,"e12"),(40.,"e40")):
        q=.5**(1/half); out=np.full(len(R),np.nan); 
        for _,g in R.groupby(["low","si"]):
            g=g.sort_values("di"); s=w=0.; last=None; buf=[]
            for i,di,e in zip(g.index,g.di,g.e):
                if last is not None: s*=q**(di-last); w*=q**(di-last)
                last=di
                while buf and buf[0][0]<=di-3: _,x=buf.pop(0); s+=x; w+=1
                out[i]=s/(w+2.); buf.append((di,np.clip(e,-6,6)))
        R[nm]=out
    return R
F=None
def params(seed,leaves=15,leaf=60,cat=0): return dict(objective="huber",alpha=2.,learning_rate=.04,num_leaves=leaves,min_data_in_leaf=leaf,feature_fraction=.4,bagging_fraction=.7,bagging_freq=1,lambda_l2=5.,verbose=-1,seed=seed,num_threads=4,categorical_feature=[cat],cat_smooth=30.,cat_l2=30.)
def one(tr,b,F,rounds=350,seeds=(0,1)):
    """fit on tr (days before b): the correction, and how large what is left will be (from errors on days the fit has not seen)"""
    cat=F.index("si"); w=.5**((b-tr.di.values)/250.); X_=tr[F].values; ms=[lgb.train(params(k,cat=cat),lgb.Dataset(X_,tr.e.values,weight=w),rounds) for k in seeds]
    fold=(tr.di.values//10)%4; r=np.zeros(len(tr))
    for k in range(4): te=fold==k; r[te]=lgb.train(params(9,cat=cat),lgb.Dataset(X_[~te],tr.e.values[~te],weight=w[~te]),rounds).predict(X_[te])
    a=np.abs(np.clip(tr.e.values-r,-7,7)); p=params(5,7,250,cat); p["objective"]="l2"; return ms,lgb.train(p,lgb.Dataset(X_,a,weight=w),150)
def use(m,x,F): return np.mean([k.predict(x[F].values) for k in m[0]],0),np.maximum(m[1].predict(x[F].values)*1.2533,.25)
if __name__=="__main__":
    t=time.time(); R=build(); R.to_pickle("mosfeat2.pkl"); print(len(R),"rows,",round(time.time()-t),"s",flush=True); F=[c for c in R.columns if c not in ("d","y","e","di","low","p_x","p_b","o0","o1","o2") and R[c].notna().any()]; first=(dt.date(2026,10,1)-dt.date(2025,10,1)).days; out=[]
    for low in (1,0):
        g=R[R.low==low]
        for b in range(first,int(g.di.max())+1,29):
            tr=g[(g.di<b-2)&(g.di>=20)]; te=g[(g.di>=b)&(g.di<b+29)]
            if len(te)==0: continue
            m=one(tr,b,F); x=te[["si","d","di","low","y","fx","rng","e12"]].copy(); x["fix"],x["sd"]=use(m,te,F); out.append(x)
        imp=pd.Series(m[0][0].feature_importance("gain"),F).sort_values(ascending=False); print("low" if low else "high","what counts:",(imp/imp.sum()).head(14).round(3).to_dict())
    P=pd.concat(out); P.to_pickle("mospred2.pkl"); print(round(time.time()-t),"s"); P["e0"]=P.fx-P.y; P["e1"]=P.fx+P.fix-P.y; P["ew"]=P.fx+P.e12-P.y; P["mo"]=[x.month for x in P.d]
    print(P.groupby(["low","mo"]).apply(lambda x:pd.Series(dict(n=len(x),before=x.e0.abs().mean(),own_errors=x.ew.abs().mean(),after=x.e1.abs().mean(),rms0=(x.e0**2).mean()**.5,rms1=(x.e1**2).mean()**.5,bias=x.e1.mean(),z=(x.e1/x.sd).std()))).round(3).to_string())

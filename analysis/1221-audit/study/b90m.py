"""Better variance model on 90 days of seconds: which regressors earn their place out of sample (fit on one half, scored on the other, both ways)"""
import numpy as np, pandas as pd
from scipy.optimize import minimize
D=np.load("/home/user/audit/d/b90.npz"); s0=int(D["s0"]); x,K,fin,st=(D[k] for k in ("x","K","fin","st")); n=len(x); lx=np.log(x); Zf=np.load("/home/user/audit/d/b90z.npz"); wd,mins,day=Zf["wd"],Zf["mins"],Zf["day"]
cs=np.concatenate([[0],np.cumsum(x)])
def rv(k,w):
    d=np.zeros(n); d[k:]=(lx[k:]-lx[:-k])**2/k; c=np.concatenate([[0],np.cumsum(d)]); o=np.full(n,np.nan); o[w:]=(c[w+1:]-c[1:-w])/w; return np.log(np.maximum(o,1e-12))
R={"5/60":rv(5,60),"10/300":rv(10,300),"10/5400":rv(10,5400),"10/86400":rv(10,86400),"60/1800":rv(60,1800),"60/300":rv(60,300),"1/20":rv(1,20),"30/900":rv(30,900)}
q=np.nonzero(st>90000)[0]; S=st[q]; Kq,fq=K[q],fin[q]; op=(wd[q]&(mins[q]>=570)&(mins[q]<600)).astype(float); half=len(q)//2; LS=(230,180,130,90,60,40,25,15)
rows=[]
for L in LS:
    i=S+300-L; done=min(max(60-L,0),60); A=(cs[i]-cs[i-done])/max(done,1); P=x[i-1]; m=(done*A+(60-done)*P)/60; w=L-40 if L>60 else (60-done)**3/10800
    d={k:v[i-1] for k,v in R.items()}; d["mv300"]=np.log(np.maximum((lx[i-1]-lx[i-301])**2/300,1e-12)); d["lnw"]=np.full(len(i),np.log(w)); d["open"]=op; d["one"]=np.ones(len(i)); d["y"]=(np.log(fq)-np.log(m))**2/w; d["g"]=np.arange(len(q)); d["L"]=np.full(len(i),L); d["dist"]=np.log(m/Kq)/np.sqrt(w); d["up"]=(fq>=Kq); rows.append(pd.DataFrame(d))
T=pd.concat(rows,ignore_index=True); T["sm"]=np.log(np.exp(T["10/86400"])); print(len(T))
A=(T.g<half).values; B=~A
def fit(cols,m):
    X=T[cols].values[m]; y=T.y.values[m]
    def f(b):
        lv=X@b[:-1]; nu=2.05+np.exp(b[-1]); e=y/np.exp(lv); from scipy.special import gammaln as gl
        ll=gl((nu+1)/2)-gl(nu/2)-.5*np.log((nu-2)*np.pi)-.5*lv-(nu+1)/2*np.log1p(e/(nu-2)); 
        r=((nu+1)/2*(e/(nu-2))/(1+e/(nu-2))-.5); return -ll.mean(),r
    b0=np.r_[np.linalg.lstsq(X,np.log(y+1e-14)+1.27,rcond=None)[0],1.1]
    def g(b):
        v,r=f(b); h=1e-4; bb=b.copy(); bb[-1]+=h; return v,np.r_[-(X*r[:,None]).mean(0),(f(bb)[0]-v)/h]
    s=minimize(g,b0,jac=True,method="L-BFGS-B",options=dict(maxiter=300)); return s.x
def score(b,cols,m):
    from scipy.special import gammaln as gl; from scipy.stats import t as Tt
    lv=T[cols].values[m]@b[:-1]; nu=2.05+np.exp(b[-1]); e=T.y.values[m]/np.exp(lv); ll=gl((nu+1)/2)-gl(nu/2)-.5*np.log((nu-2)*np.pi)-.5*lv-(nu+1)/2*np.log1p(e/(nu-2)); z=T.dist.values[m]/np.exp(lv/2); p=Tt.cdf(z*np.sqrt(nu/(nu-2)),nu); up=T.up.values[m]; pr=np.where(up,p,1-p); return -ll.mean(),-np.log(np.maximum(pr,1e-9)).mean(),z,p
base=["one","5/60","10/300","10/5400"]
for nm,cols in (("now",base),("+24h",base+["10/86400"]),("+horizon",base+["lnw"]),("+open",base+["open"]),("+60s/30min",base+["60/1800"]),("+30s/15min",base+["30/900"]),("+move 5min",base+["mv300"]),("+1s/20s",base+["1/20"]),("+24h+horizon",base+["10/86400","lnw"]),("+24h+horizon+open",base+["10/86400","lnw","open"]),("+24h+horizon+open+move",base+["10/86400","lnw","open","mv300"]),("+24h+horizon+open+move+60s/30min",base+["10/86400","lnw","open","mv300","60/1800"]),("+all",base+["10/86400","lnw","open","mv300","60/1800","30/900","1/20"])):
    b1=fit(cols,A); b2=fit(cols,B); s1=score(b1,cols,B); s2=score(b2,cols,A); print(f"{nm:36s} likelihood out {-(s1[0]+s2[0])/2:.4f}  direction log loss out {(s1[1]+s2[1])/2:.5f} ({s2[1]:.5f}/{s1[1]:.5f})  df {2.05+np.exp(b1[-1]):.1f}/{2.05+np.exp(b2[-1]):.1f}  coefs "+" ".join(f"{c}:{v:.2f}" for c,v in zip(cols,b1[:-1])),flush=True)

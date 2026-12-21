"""90 days of BTC seconds (Binance): the corrected model's form refitted, and how often the 5m leader is wrong once z has reached a level."""
import glob, numpy as np, pandas as pd, time, datetime as dt
from zoneinfo import ZoneInfo
from scipy.optimize import minimize
t0=time.time(); fs=sorted(glob.glob("/home/user/audit/d/bin1s/*.npy")); s0=int(dt.datetime.fromisoformat(fs[0][-14:-4]+"T00:00:00+00:00").timestamp()); x=np.concatenate([np.load(f) for f in fs]).astype(np.float64)
x=pd.Series(x).ffill(limit=30).values; n=len(x); lx=np.log(x)
def rv(k,w):
    d=np.full(n,np.nan); d[k:]=(lx[k:]-lx[:-k])**2/k; c=np.nancumsum(np.nan_to_num(d)); o=np.full(n,np.nan); o[w:]=(c[w:]-c[:-w])/w; return np.maximum(o,1e-12)
r1,r5,r10,r90=rv(1,60),rv(5,60),rv(10,300),rv(10,5400)
cs=np.concatenate([[0],np.cumsum(x)])
tw=lambda e:(cs[e]-cs[e-60])/60          # mean of the 60 seconds before index e
st=np.arange(6000,n-400,300); K=tw(st); fin=tw(st+300)
def at(left):                             # state left seconds before the end, known up to second i-1
    i=st+300-left; done=np.clip(60-left,0,60); A=(cs[i]-cs[i-done])/np.maximum(done,1); S=x[i-1]; m=(done*A+(60-done)*S)/60; w=left-40 if left>60 else (60-done)**3/10800; return i,m,w
X=[];Y=[];W=[];G=[]
for L in (230,180,130,90,60,40,25,15):
    i,m,w=at(L); X.append(np.stack([np.ones(len(i)),np.log(r1[i-1]),np.log(r5[i-1]),np.log(r10[i-1]),np.log(r90[i-1])],1)); Y.append((np.log(fin)-np.log(m))**2/w); W.append(np.full(len(i),L)); G.append(np.arange(len(i)))
X=np.concatenate(X);Y=np.concatenate(Y);W=np.concatenate(W);G=np.concatenate(G); ok=np.isfinite(X).all(1)&np.isfinite(Y); half=len(st)//2
def nll(c,m):   # student t (5 df) likelihood of the standardised error
    lv=X[m]@c; return np.mean(.5*lv+3*np.log1p(Y[m]/np.exp(lv)/3))
def fit(m,cols):
    f=lambda b:nll(np.insert(np.zeros(5-len(cols)),0,[]) if 0 else np.array([b[cols.index(j)] if j in cols else 0 for j in range(5)]),m)
    r=minimize(f,[-1]+[.8/(len(cols)-1)]*(len(cols)-1),method="Nelder-Mead",options=dict(maxiter=1500,fatol=1e-7,xatol=1e-4)); return np.array([r.x[cols.index(j)] if j in cols else 0 for j in range(5)]),r.fun
A=ok&(G<half); B=ok&(G>=half)
for cols in ([0,1,3,4],[0,2,3,4]):
    c,v=fit(A,cols); print("fit on the first 45 days",np.round(c,3),"nll in",round(v,4),"out",round(nll(c,B),4))
c,_=fit(ok,[0,2,3,4]); print("all days",np.round(c,3)); np.save("/home/user/audit/d/b90_c.npy",c)
e2=Y/np.exp(X@c); print("mean e2 by seconds left",{L:round(float(e2[ok&(W==L)].clip(max=50).mean()),2) for L in np.unique(W)},"halves",round(float(e2[A].clip(max=50).mean()),2),round(float(e2[B].clip(max=50).mean()),2))
np.savez("/home/user/audit/d/b90.npz",s0=s0,x=x,r5=r5,r10=r10,r90=r90,K=K,fin=fin,st=st); print(round(time.time()-t0,1),"s",len(st),"windows")

import numpy as np, pandas as pd, tape, endval, warnings; warnings.filterwarnings("ignore")
from scipy.stats import norm as ND
from tape import kind,end_of
tape.vols(); M=tape.load(); W=endval.results(); R=[]
for k,A in M.items():
    T=end_of(k); kd=kind(k)[1]
    if k not in W or kd not in("5m","15m") or A[-1,0]<T-100: continue
    left=T-A[:,0]; b,a=A[:,3],A[:,5]; m=(a+b)/2; ok=np.isfinite(m)&(b>0)&(a-b<=.06)&(left>=60)&(left<100)
    for i in np.nonzero(ok)[0]: R.append((k,kind(k)[0],kd,T,left[i],A[i,2],m[i],W[k]))
D=pd.DataFrame(R,columns=["slug","coin","kind","T","left","f","mid","w"]); D=D[(D.mid>.02)&(D.mid<.98)]; d=ND.ppf(np.clip(D.f,1e-4,1-1e-4)); ll=lambda p:-(D.w*np.log(np.clip(p,.003,.997))+(1-D.w)*np.log(1-np.clip(p,.003,.997)))
print(len(D),"looks in",D.slug.nunique(),"windows; book",round(ll(D.mid).mean(),4),"as it is",round(ll(D.f).mean(),4))
for add in (0,5,10,15,20,30):
    s=np.minimum(D.left-40+add,60); p=ND.cdf(d*np.sqrt(60/s)); e=(ll(D.f)-ll(p)).groupby(D["T"]).agg(["sum","size"]); print(f"left - 40 s + {add:2d}: {ll(p).mean():.4f}, distance to the book {100*np.abs(p-D.mid).mean():.1f}c")
for c,g in D.groupby("coin"): 
    q=lambda p:ll(p)[g.index].mean(); print(c,g.slug.nunique(),"windows: book",round(q(D.mid),3),"as it is",round(q(D.f),3),"fixed",round(q(pd.Series(ND.cdf(d*np.sqrt(60/np.minimum(D.left-40,60))),D.index)),3),"+10 s",round(q(pd.Series(ND.cdf(d*np.sqrt(60/np.minimum(D.left-30,60))),D.index)),3))

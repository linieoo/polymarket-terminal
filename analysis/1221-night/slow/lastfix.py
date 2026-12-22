"""Our price in the last 100 s before the end of the 5m/15m windows: sd_ahead never goes below one minute, but an average over the last minute is only (left - 40 s) away.  lastfix.py"""
import numpy as np, pandas as pd, tape, endval, warnings; warnings.filterwarnings("ignore")
from scipy.stats import norm as ND
from tape import kind,end_of
def fix(M,floor=8.):
    out={}
    for k,A in M.items():
        if kind(k)[1] in("5m","15m"):
            A=A.copy(); s=np.maximum(end_of(k)-A[:,0]-40.,floor); z=s<60; d=ND.ppf(np.clip(A[z,2],1e-4,1-1e-4)); A[z,2]=np.clip(ND.cdf(d*np.sqrt(60./s[z])),.001,.999)
        out[k]=A
    return out
if __name__=="__main__":
    tape.vols(); M=tape.load(); N=fix(M); W=endval.results(); R=[]
    for k,A in M.items():
        T=end_of(k); kd=kind(k)[1]
        if k not in W or kd not in("5m","15m") or A[-1,0]<T-100: continue
        left=T-A[:,0]; b,a=A[:,3],A[:,5]; ok=np.isfinite(b)&np.isfinite(a)&(b>0)&(a-b<=.06); m=(a+b)/2
        for lo,hi in ((60,70),(70,80),(80,90),(90,100),(100,120)):
            z=ok&(left>=lo)&(left<hi)
            if not z.any(): continue
            w=W[k]; ll=lambda p:(-(w*np.log(np.clip(p,.005,.995))+(1-w)*np.log(1-np.clip(p,.005,.995)))).mean(); R.append((k,kd,T,lo,ll(A[z,2]),ll(N[k][z,2]),ll(m[z]),np.abs(A[z,2]-m[z]).mean(),np.abs(N[k][z,2]-m[z]).mean(),((m[z]>.03)&(m[z]<.97)).any()))
    D=pd.DataFrame(R,columns=["slug","kind","T","lo","ours","fixed","book","g0","g1","open"]); D=D[D.open]
    for lo,y in D.groupby("lo"):
        e=y.ours-y.fixed; s=e.groupby(y["T"]).agg(["sum","size"]); t=e.mean()/max(np.sqrt(((s["sum"]-s["size"]*e.mean())**2).sum())/len(e),1e-9)
        print(f"{lo:3d} s left: {len(y):3d} markets | log loss ours {y.ours.mean():.3f}, fixed {y.fixed.mean():.3f} (better by {e.mean():+.3f}, t {t:+.1f}), book {y.book.mean():.3f} | distance to the book {100*y.g0.mean():.1f}c -> {100*y.g1.mean():.1f}c")

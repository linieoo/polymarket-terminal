"""Better volatility forecast for the next minutes to hours: minute ranges (high, low) next to closes.  v1.py BTCUSDT"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/work","/home/user/audit/hr"]; import numpy as np, pandas as pd, fair, volm2, warnings; warnings.filterwarnings("ignore")
from scipy.stats import t as TD; from scipy.optimize import minimize
sym=sys.argv[1]; F=fair.Fair(sym); n=len(F.lp)-1; r2=np.diff(F.lp)**2; gk=np.maximum(.5*(F.hi-F.lo)**2-(2*np.log(2)-1)*(F.c-F.o)**2,0)
g=np.arange(int(F.ts[0]),int(F.ts[-1])+90*86400,60); cc=volm2.cell(g); se=F.se[cc[:n]]
def roll(u,W):
    cs=np.r_[0,np.cumsum(u)]; X=np.full((n+1,len(W)),np.nan)
    for j,w in enumerate(W): X[w:,j]=(cs[w:]-cs[:-w])/w
    return X
W0=[5,15,60,360,1440,10080,43200]; C=roll(r2/se,W0); G=roll(gk/se,[1,2,3,5,10,15,30,60,120,360,1440,10080,43200]); eps=np.nanmedian(C[:,4])*.02; print("gk / close variance",round(np.nanmean(gk[-300000:]/se[-300000:])/np.nanmean(r2[-300000:]/se[-300000:]),3))
LC=np.log(C+eps); LG=np.log(G+eps*.3); name=[1,2,3,5,10,15,30,60,120,360,1440,10080,43200]; ix=lambda *w:[name.index(x) for x in w]
cr=np.r_[0,np.cumsum(r2)]; cg=np.r_[0,np.cumsum(gk)]; tr1=int((pd.Timestamp("2026-09-01").timestamp()-F.t0)//60); te1=n
S={"closes (now)":LC,"ranges, same windows":LG[:,ix(5,15,60,360,1440,10080,43200)],"ranges + 1,2,30,120":LG,"closes and ranges":np.c_[LC,LG]}
res={}
for h in (5,8,18,38,80,120,180):
    tr=np.arange(43300,tr1-h,7); te=np.arange(tr1,te1-h,7); line=[]; day=(te*60+F.t0)//86400
    for nm,L in S.items():
        for tg in ("c","g"):
            sv=F.cse[tr+h]-F.cse[tr]; csu=cr if tg=="c" else cg; rv=np.log((csu[tr+h]-csu[tr])/sv+eps); A=np.c_[np.ones(len(tr)),L[tr]]; ok=np.isfinite(A).all(1); b=np.linalg.lstsq(A[ok],rv[ok],rcond=None)[0]
            f=lambda i:np.exp(np.c_[np.ones(len(i)),L[i]]@b)*(F.cse[i+h]-F.cse[i]); y=(F.lp[tr+h]-F.lp[tr])/np.sqrt(f(tr)); m=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[0.,1.6],method="Nelder-Mead").x; v=f(te); z=(F.lp[te+h]-F.lp[te])/np.sqrt(v); ll=TD.logpdf(z*np.exp(m[0]),np.exp(m[1]))+m[0]-.5*np.log(v); res[(h,nm,tg)]=ll; real=np.log((cg[te+h]-cg[te])/(F.cse[te+h]-F.cse[te])+eps); p=np.log(v/(F.cse[te+h]-F.cse[te])); r=np.corrcoef(real,p)[0,1]**2; line.append((nm,tg,ll,r))
    base=line[0][2]; print(f"{h:3d} min:"," | ".join(f"{nm} ({tg}) r2 {r:.3f} gain {1000*(ll-base).mean():+.2f} (t {(lambda d:d.mean()/d.std()*len(d)**.5)(pd.Series(ll-base).groupby(day).mean()):+.1f})" for nm,tg,ll,r in line),flush=True)

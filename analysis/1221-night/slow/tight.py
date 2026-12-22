"""The calm rule on every live offer of the slower markets with limits on the spread and on the gap itself (a big gap: the market knows something).  Leftovers at the result.  tight.py"""
import numpy as np, pandas as pd, tape, tapeseq, tapeadj, lastfix, endval, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from tape import kind,deltas,end_of,fee
from tapeseq import LIM
tape.vols(); M=lastfix.fix({k:v for k,v in tape.load().items() if kind(k)[1] not in("5m","15m")}); W=endval.results(); E,_=endval.ends(M,"result",W); ST={}
for k,A in M.items(): d=deltas(A[:,0],A[:,1],A[:,2],k); ST[k]=np.r_[0,np.cumsum(d[:-1]*np.diff(np.log(A[:,1])))]
def sim(N,m,x,sp=9.,top=9.,late=0,usd=20.,kinds=None):
    out=[]
    for k,A in N.items():
        co,kd=kind(k)
        if kinds and kd not in kinds: continue
        lo,hi=LIM[kd]; fr=fee(co,kd); t,S,f,b,bu,a,au=A.T; H=ST[k]; T=end_of(k); left=(T-t)/60; rec=[0,0.,0.,0.]
        for y in (1,0):
            sg=1 if y else -1; ask,ua,fv,bid,ub=(a,au,f,b,bu) if y else (1-b,bu/np.maximum(b,1e-3)*(1-b),1-f,1-a,au/np.maximum(a,1e-3)*(1-a)); e=fv-ask-fr*ask*(1-ask); s_=np.where(np.isfinite(a-b),a-b,9.)
            en=(e>=m)&(e<=top)&(s_<=sp+1e-9)&(left>=lo)&(left<=hi)&(ask>=.15)&(ask<=.95)&(ua>=1); ex=(bid-fr*bid*(1-bid)>=fv+x)&(left>=1)&(bid>0)
            if late: g=np.r_[False,np.diff(t)<=40]; en=en&g&np.r_[False,en[:-1]]; ex=ex&g&np.r_[False,ex[:-1]]
            p=[0.,0.,0.]; last=-1e9; n=0
            for i in np.nonzero(en|ex)[0]:
                if p[0]>1e-6 and ex[i]: s=min(p[0],ub[i]/bid[i]); c=p[1]*s/p[0]; h=p[2]*s/p[0]; g=s*(bid[i]-fr*bid[i]*(1-bid[i]))-c; rec[2]+=g; rec[3]+=g-(sg*s*H[i]-h); p=[p[0]-s,p[1]-c,p[2]-h]; continue
                if not en[i] or n>=10 or t[i]<last+300: continue
                z=min(usd-p[1],ua[i])
                if z<1 or z/ask[i]<5: continue
                s=z/ask[i]; p=[p[0]+s,p[1]+s*(ask[i]+fr*ask[i]*(1-ask[i])),p[2]+sg*s*H[i]]; last=t[i]; n+=1; rec[0]+=1; rec[1]+=z
            if p[0]>1e-6: v=E.get(k,A[-1,2]); v=v if y else 1-v; g=p[0]*v-p[1]; rec[2]+=g; rec[3]+=g-(sg*p[0]*H[-1]-p[2])
        if rec[0]: out.append((k,co,kd,T,*rec))
    return pd.DataFrame(out,columns=["slug","coin","kind","T","n","put","plain","free"])
def f(P):
    if not len(P): return "-"
    r=lambda c:(lambda g,u:(lambda q:f"{P[c].sum():+5.0f} = {100*q:+5.1f}% ±{100*np.sqrt(((g-q*u)**2).sum())/P.put.sum():4.1f}")(P[c].sum()/P.put.sum()))(P.groupby("T")[c].sum(),P.groupby("T").put.sum()); return f"{P.n.sum():3.0f} buys ${P.put.sum():5.0f} plain {P.plain.sum():+5.0f} | no direction {r('free')}"
def go(a):
    lam,m,x,sp,top,l,ks=a; return a,sim(tapeadj.adjust(M,lam) if lam else M,m,x,sp,top,l,20.,ks)
if __name__=="__main__":
    J=[(lam,m,x,sp,top,l,None) for lam in (0.,.5,1.) for m in (.02,.03) for x in (-.01,0.) for sp in (9.,.04,.02) for top in (9.,.06,.045) for l in (0,1)]
    with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
    for lam in (0.,.5,1.):
        for m in (.02,.03):
            for x in (0.,):
                for sp in (9.,.04,.02):
                    for top in (9.,.06,.045): print(f"usual gap out {lam:.1f}, from {100*m:.0f}c up to {'any' if top>1 else f'{100*top:.1f}c'}, spread {'any' if sp>1 else f'{100*sp:.0f}c at most'}: at once {f(Z[lam,m,x,sp,top,0,None])} || 5 s later {f(Z[lam,m,x,sp,top,1,None])}",flush=True)

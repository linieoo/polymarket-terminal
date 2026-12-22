"""The calm rule in short windows (ETH, SOL, XRP), buying only offers that themselves came down in the last 5 s / only gaps our own price opened / all.  Every live offer; leftovers at the result; direction taken out with the coin's price (kind) and plain.  cheaper.py"""
import numpy as np, pandas as pd, tape, tapeseq, tapeadj, lastfix, endval, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from tape import kind,deltas,end_of,fee
from tapeseq import LIM
tape.vols(); M=lastfix.fix({k:v for k,v in tape.load().items() if kind(k)[1] in("5m","15m") and kind(k)[0]!="btc"}); W=endval.results(); E,_=endval.ends(M,"result",W); E2,_=endval.ends(M,"middle",W)
def sim(M,m,x,who,late=0,usd=20.,hold=0):
    out=[]
    for k,A in M.items():
        co,kd=kind(k); lo,hi=LIM[kd]; fr=fee(co,kd); t,S,f,b,bu,a,au=A.T; d=deltas(t,S,f,k); H=np.r_[0,np.cumsum(d[:-1]*np.diff(np.log(S)))]; T=end_of(k); left=(T-t)/60; rec=[0,0.,0.,0.,0.]
        for y in (1,0):
            sg=1 if y else -1; ask,ua,fv,bid,ub=(a,au,f,b,bu) if y else (1-b,bu/np.maximum(b,1e-3)*(1-b),1-f,1-a,au/np.maximum(a,1e-3)*(1-a)); e=fv-ask-fr*ask*(1-ask); da=np.r_[0,np.diff(ask)]; df=np.r_[0,np.diff(fv)]; near=np.r_[False,np.diff(t)<=8]
            w=np.ones(len(t),bool) if who=="all" else near&(da<=-.01) if who=="offer" else near&(da>-.01)&(df>=.005) if who=="ours" else near&(da<=-.01)&(df<.01)
            en=w&(e>=m)&(left>=lo)&(left<=hi)&(ask>=.15)&(ask<=.95)&(ua>=1); ex=(bid-fr*bid*(1-bid)>=fv+x)&(left>=1)&(bid>0)
            if late: g=np.r_[False,np.diff(t)<=40]; en=np.r_[False,en[:-1]]&g&(e>=m)&(ua>=1); ex=ex&g&np.r_[False,ex[:-1]]
            p=[0.,0.,0.]; last=-1e9
            for i in np.nonzero(en|(ex&(not hold)))[0]:
                if p[0]>1e-6 and ex[i] and not hold: s=min(p[0],ub[i]/bid[i]); c=p[1]*s/p[0]; h=p[2]*s/p[0]; g=s*(bid[i]-fr*bid[i]*(1-bid[i]))-c; rec[2]+=g; rec[3]+=g-(sg*s*H[i]-h); rec[4]+=g-(sg*s*H[i]-h); p=[p[0]-s,p[1]-c,p[2]-h]; continue
                if not en[i] or t[i]<last+60: continue
                z=min(usd-p[1],ua[i])
                if z<1: continue
                s=z/ask[i]; p=[p[0]+s,p[1]+s*(ask[i]+fr*ask[i]*(1-ask[i])),p[2]+sg*s*H[i]]; last=t[i]; rec[0]+=1; rec[1]+=z
            if p[0]>1e-6:
                for EE,q in ((E,3),(E2,4)): v=EE.get(k,f[-1]); v=v if y else 1-v; g=p[0]*v-p[1]; rec[q]+=g-(sg*p[0]*H[-1]-p[2]); rec[2]+=g if q==3 else 0
        if rec[0]: out.append((k,co,kd,T,*rec))
    return pd.DataFrame(out,columns=["slug","coin","kind","T","n","put","plain","free","freem"])
def f(P):
    if not len(P): return "-"
    r=lambda c:(lambda g,u:(lambda q:f"{P[c].sum():+5.0f} = {100*q:+5.1f}% ±{100*np.sqrt(((g-q*u)**2).sum())/P.put.sum():4.1f}")(P[c].sum()/P.put.sum()))(P.groupby("T")[c].sum(),P.groupby("T").put.sum()); return f"{P.n.sum():3.0f} buys ${P.put.sum():5.0f} plain {r('plain')} | no direction, result {r('free')}, middle {r('freem')}"
def go(a):
    lam,m,x,who,l,h=a; return a,sim(tapeadj.adjust(M,lam) if lam else M,m,x,who,l,20.,h)
if __name__=="__main__":
    J=[(lam,m,-.01,who,l,h) for lam in (0.,1.) for m in (.02,.03,.04) for who in ("all","offer","ours") for l in (0,1) for h in (0,)]
    with ProcessPoolExecutor(4) as ex: Z=dict(ex.map(go,J))
    for kd in ("15m","5m"):
        for lam in (0.,1.):
            for m in (.02,.03,.04):
                for l in (0,1):
                    for who in ("all","offer","ours"): P=Z[lam,m,-.01,who,l,0]; print(f"{kd:3s} {'gap out' if lam else 'plain  '} {100*m:.0f}c {'5 s later' if l else 'at once  '} {who:5s} | {f(P[P.kind==kd])}",flush=True)

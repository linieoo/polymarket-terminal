"""The calm rule (v16, v17) on every offer of the live tape, not only on those somebody took: buy 4c+ under our price, one $20 order a side, sell into a bid that pays our price less 1c. One look every 5 s; 'late' acts one look later and only if it is still good. tapeseq.py [EDGE] [EXIT] [USD]"""
import sys, numpy as np, pandas as pd, tape
from tape import kind, fee, deltas, end_of
ENDS={}  # worth of a Yes share at the end of the tape by market (endval.py); empty = our own price
LIM={"5m":(1.7,4.8),"1h":(4,50),"4h":(8,180),"15m":(1.5,13),"strikes":(4,114),"noon":(15,720),"daily":(15,720),"1d":(15,175)}
def sim(M,m=.04,x=-.01,usd=20.,late=0,q0=.15,q1=.95,gap=300.,nmax=10):
    out=[]
    for k,A in M.items():
        co,kd=kind(k); lo,hi=LIM[kd]; fr=fee(co,kd); t,S,f,b,bu,a,au=A.T; dl=deltas(t,S,f,k); hed=np.r_[0,np.cumsum(dl[:-1]*np.diff(np.log(S)))]; T=end_of(k); left=(T-t)/60; n=0; last=-1e9; done=t[-1]>=T-60
        pos={1:[0.,0.,0.],0:[0.,0.,0.]}; raw=hd=0.; put=0.; nb=ns=0
        def side(i,y): return (a[i],au[i],b[i],bu[i],f[i]) if y else (1-b[i],bu[i]/max(b[i],1e-3)*(1-b[i]),1-a[i],au[i]/max(a[i],1e-3)*(1-a[i]) if a[i]>0 else 0.,1-f[i])
        for i in range(late,len(t)):
            if late and t[i]-t[i-1]>40: continue
            for y in (1,0):
                sg=1 if y else -1; ask,uask,bid,ubid,fv=side(i,y); p=pos[y]
                if p[0]>0 and np.isfinite(bid) and bid>0 and left[i]>=1:
                    good=lambda bb,ff:bb-fr*bb*(1-bb)>=ff+x
                    if good(bid,fv) and (not late or good(side(i-1,y)[2],side(i-1,y)[4])):
                        s=min(p[0],ubid/bid); c=p[1]*s/p[0]; h=p[2]*s/p[0]; raw+=s*(bid-fr*bid*(1-bid))-c; hd+=sg*s*hed[i]-h; p[0]-=s; p[1]-=c; p[2]-=h; ns+=1
                if not np.isfinite(ask) or not lo<=left[i]<=hi or not q0<=ask<=q1 or n>=nmax or t[i]<last+gap: continue
                if fv-ask-fr*ask*(1-ask)>=m and (not late or side(i-1,y)[4]-side(i-1,y)[0]-fr*side(i-1,y)[0]*(1-side(i-1,y)[0])>=m):
                    u=min(usd-p[1],uask)
                    if u<1 or u/ask<5: continue
                    s=u/ask; p[0]+=s; p[1]+=s*(ask+fr*ask*(1-ask)); p[2]+=sg*s*hed[i]; n+=1; last=t[i]; put+=u; nb+=1
        for y in (1,0):
            p=pos[y]
            if p[0]>0: e1=ENDS.get(k); fy=f[-1] if e1 is None else e1; fv=fy if y else 1-fy; fv=round(fv) if e1 is None and done and min(fv,1-fv)<.1 else fv; raw+=p[0]*fv-p[1]; hd+=(1 if y else -1)*p[0]*hed[-1]-p[2]
        if nb: out.append((k,co,kd,T,nb,ns,put,raw,raw-hd,done))
    return pd.DataFrame(out,columns=["slug","coin","kind","T","buys","sales","put","raw","free","done"])
def line(nm,P):
    if not len(P): return
    g=P.groupby("T").free.sum(); print(f"{nm:24s} {P.buys.sum():4d} buys in {len(P):3d} markets, ${P.put.sum():6.0f} in | raw {P.raw.sum():+7.1f} direction-free {P.free.sum():+7.1f} = {100*P.free.sum()/P.put.sum():+5.1f}% (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f} by end) | markets up {100*(P.raw>0).mean():.0f}%",flush=True)
if __name__=="__main__":
    m=float(sys.argv[1])/100 if len(sys.argv)>1 else .04; x=float(sys.argv[2])/100 if len(sys.argv)>2 else -.01; usd=float(sys.argv[3]) if len(sys.argv)>3 else 20.
    tape.vols(); M=tape.load(); T=np.concatenate([v[:,0] for v in M.values()]); print(len(M),"markets",pd.to_datetime(T.min(),unit="s"),"-",pd.to_datetime(T.max(),unit="s"))
    for late in (0,1):
        P=sim(M,m,x,usd,late); print("== at once" if not late else "== one look later, if still good"); line("all but 15m",P[P.kind!="15m"])
        for (kd,co),g in P.groupby(["kind","coin"]): line(f"  {kd} {co}",g)

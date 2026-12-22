"""How wide are the live books of the slower markets, all the time and at our signals? (tonight's tape)"""
import tape, tapeadj, numpy as np, pandas as pd
tape.vols(); M={k:v for k,v in tape.load().items() if tape.kind(k)[1] not in("15m","5m")}; U=tapeadj.adjust(M,1.); LIM={"1h":(4,50),"4h":(8,180),"strikes":(4,114),"noon":(15,720),"daily":(15,720),"1d":(15,175)}
R=[]
for k,A in M.items():
    co,kd=tape.kind(k); t,S,f,b,bu,a,au=A.T; left=(tape.end_of(k)-t)/60; lo,hi=LIM[kd]; mid=(a+b)/2; ok=(left>=lo)&(left<=hi)&(a>=.15)&(b<=.85)&np.isfinite(mid); u=U[k][:,2]
    for yes in (1,0):
        ask,ff,uu=(a,f,u) if yes else (1-b,1-f,1-u); fe=.01*ask*(1-ask); e=uu-ask-fe; e0=ff-ask-fe
        for i in np.nonzero(ok)[0]: R.append((co,kd,k,yes,t[i],a[i]-b[i],e[i],e0[i],au[i] if yes else bu[i]))
P=pd.DataFrame(R,columns=["coin","kind","slug","yes","t","spread","e","e0","usd"]); P["sig"]=P.e>=.02; P["sig0"]=P.e0>=.04
q=lambda x:" ".join(f"{100*x.quantile(z):.0f}c" for z in (.1,.25,.5,.75,.9))
print("spread (10/25/50/75/90%)"); 
for (kd,co),g in P.groupby(["kind","coin"]): print(f"{kd:8s}{co} all looks {q(g.spread)} | at v25 signals ({g.sig.mean()*100:.1f}% of looks) {q(g[g.sig].spread) if g.sig.any() else '-'} | at v17 signals ({g.sig0.mean()*100:.1f}%) {q(g[g.sig0].spread) if g.sig0.any() else '-'}")
print("all", q(P.spread),"| v25", q(P[P.sig].spread),"| v17",q(P[P.sig0].spread))

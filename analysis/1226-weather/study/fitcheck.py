"""the bots' fit of Kalshi's prices (pure Python) against the study's grid"""
import sys,time; sys.path.insert(0,"/home/user/polymarket-terminal/src"); sys.argv=["x"]
from kmin import *
from polysim.kalshi import Strike, fit as kfit
O=[o for o in load_min(("new",)) if o.kind=="high"][:12]; bad=[]; n=0; T=0
for o in O:
    S=[Strike(str(i),*e) for i,e in enumerate(o.edge)]; ix=np.arange(0,len(o.t),max(1,len(o.t)//40)); mu,sd,s=fit_many(o,o.q[ix])
    for k,i in enumerate(ix):
        q=np.where(np.isfinite(o.q[i]),o.q[i],[[0.,1.]]); m=[b+.02 if a-b>.3 else (a+b)/2 for b,a in q]; tot=sum(m)
        if not .6<tot<1.7: continue
        od=np.argsort([x.lo for x in S]); t=time.perf_counter(); r=kfit([S[j] for j in od],[m[j]/tot for j in od]); T+=time.perf_counter()-t; n+=1; bad.append((r[0]-mu[k],r[1]-sd[k],r[0],mu[k],r[1],sd[k]))
b=np.array(bad); print(n,"fits, each",round(1e6*T/n),"us; mean differs by",np.abs(b[:,0]).mean().round(3),"max",np.abs(b[:,0]).max().round(2),"spread by",np.abs(b[:,1]).mean().round(3),"max",np.abs(b[:,1]).max().round(2)); print(b[np.abs(b[:,0]).argsort()[-4:]].round(2)); print(b[np.abs(b[:,1]).argsort()[-4:]].round(2))

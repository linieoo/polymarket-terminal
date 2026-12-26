"""is our forecast worth more right after new runs have come in? pooled weights and gains by hours since the runs' start (UTC hour mod 12).  fresheval.py day.pkl"""
import sys; fn=sys.argv[1]; sys.argv=["x",fn]
from dayeval import *
D=load(fn); ev=D.ev.values; q=mids(ev,D.tau.values.astype("int64")); s=q.sum(1); PM=chances(D); D["u"]=((D.tau.values//3600)%12).astype(int); D["i"]=np.arange(len(D))
for kind,lim in (("high",1.3),("lowe",1.6)):
    for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,9)):
        print(kind,f"hours {h0}..{h1} of the day; by hours since the runs' start (0 or 12 UTC):")
        for a,b in ((0,3),(3,5),(5,6),(6,7),(7,8),(8,10),(10,12)):
            g=(D.kind==kind).values&(D.h>=h0).values&(D.h<h1).values&(D.u>=a).values&(D.u<b).values&np.isfinite(s)&(s<lim)&(s>.8)
            if g.sum()<200: continue
            Q=np.clip(q[g]/s[g][:,None],1e-4,1); pm=PM[g]; W=D.w.values[g]; d=D.d.values[g]; r=np.arange(len(W)); x=fit(pm,Q,W); ds=np.sort(np.unique(d)); half=np.isin(d,ds[::2]); xa,xb=fit(pm[half],Q[half],W[half]),fit(pm[~half],Q[~half],W[~half]); p=np.where(half[:,None],pool(pm,Q,xb),pool(pm,Q,xa)); g1=np.log(np.maximum(p[r,W],1e-4))-np.log(np.maximum(Q[r,W],1e-4)); y=pd.Series(g1).groupby(d).mean()
            print(f"   +{a}..{b} h: n {g.sum()}, weights {x[0]:.2f}/{x[1]:.2f}, gain on days not fitted {1000*g1.mean():+.0f}/1000 (t {y.mean()/y.std()*len(y)**.5:.1f})")

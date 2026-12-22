"""The wallet study again with the hedge scaled to what it should be (slope 0.864 measured on all trades)"""
import numpy as np, pandas as pd, sys, io, contextlib
A=pd.read_pickle("wslowA.pkl"); B0=float(sys.argv[1]) if len(sys.argv)>1 else .864
A["hp"]=A.ret-A.hret; A["hret"]=A.ret-B0*A.hp; A["h"]=A.hret*A["size"]; A.to_pickle("wslowA2.pkl")
s=open("wslow5.py").read().replace('"wslowA.pkl"','"wslowA2.pkl"'); open("wslow5b.py","w").write(s)
import wslow5b as w; A=w.A; A["b6"]=(A.lefth//6).astype(int)
src=open("wslow6.py").read().split("for lab,k in")[0].replace("import numpy as np, pandas as pd, sys, wslow5 as w","import numpy as np, pandas as pd, sys, wslow5b as w"); exec(src.split("A=w.A;")[1].join(["A=w.A;",""]) if 0 else src)
def reg(P,yc,cols=("edge","G","B"),fe=None):
    X=pd.DataFrame(dict(edge=100*P.edge,G=P.G,B=P.B,q=P.q,q2=P.q**2,ll=np.log(P.lefth),betw=(P.kind=="between")*1.,eth=(P.coin=="eth")*1.),index=P.index); y=100*P[yc]; g=P["T"].astype(str)+P.sd2.astype(str)+(P.lefth//24).astype(str); m=fit(y-y.groupby(g).transform("mean"),X-X.groupby(g).transform("mean"),P["T"].values); return {c:f"{m.params[c]:+.2f} (t {m.tvalues[c]:+.1f})" for c in cols}
D=A.groupby(["wallet","half","day"]).agg(h=("h","sum"),usd=("usd","sum")).reset_index(); g=D.groupby(["wallet","half"]); t=(g.h.mean()/g.h.std()*g.size()**.5)[(g.size()>=8)&(g.usd.sum()>=1000)].unstack("half").dropna(); print("persistence: wallets",len(t),"rank corr of t",round(t[False].corr(t[True],method="spearman"),2))
sm=D.groupby(["wallet","half"]).agg(h=("h","sum"),usd=("usd","sum"))
for lo,hi in ((-99,-1),(-1,0),(0,1),(1,1.7),(1.7,99)):
    x=t[(t[False]>lo)&(t[False]<=hi)].index; y=sm.loc[[(i,True) for i in x]]; print(f"  t in Nov {lo}..{hi}: {len(x)} wallets, Dec {100*y.h.sum()/y.usd.sum():+.2f}% on ${y.usd.sum():,.0f}, share up {np.mean(y.h>0):.2f}")
k=w.base&(A.q>=.5)&(A.edge>-.05); P=A[k].drop_duplicates(["market","sd2","b6"])
print("favourites: hedged",reg(P,"hret"),"raw",reg(P,"ret")); 
for h in (False,True): print("   Dec" if h else "   Nov",reg(P[P.half==h],"hret"))
f=lambda c:A[w.base&(A.q>=.5)&c].drop_duplicates(["market","sd2"])
for m in (0,.01,.02): print(f"edge>={m}: good bought, bad not:",w.res(f((A.edge>=m)&(A.G>0)&(A.B<=0))),"\n      all:",w.res(f(A.edge>=m)))

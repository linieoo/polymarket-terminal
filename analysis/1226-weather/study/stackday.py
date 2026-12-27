"""the stacked forecast (newest runs + learned day-old) as rows for the money tests; prints log scores against the old mix"""
import sys; sys.argv=["x"]
from dayeval import *
S=pd.read_pickle("stack.pkl"); S=S.drop_duplicates(["st","d","kind","h"]).set_index(["st","d","kind","h"]); st_=[str(s) for s in np.load("runs.npz")["st"]]
F=pd.read_pickle("day.pkl"); F["st"]=np.array(st_)[F.si.values]; k=pd.MultiIndex.from_arrays([F.st,F.d,F.kind,F.h]); F["raw"]=S.raw.reindex(k).values; F["di2"]=S.di.reindex(k).values; G=F[F.raw.notna()&(F.di2>=5)].copy(); O=G.copy(); G["mu"]=G.raw; G["sh"]=0.
G.to_pickle("day_stack.pkl"); O.to_pickle("day_stackold.pkl"); a,b=load("day_stack.pkl"),load("day_stackold.pkl"); r=np.arange(len(a)); one=lambda D,w,g:-np.log(np.maximum(chances(D,w)[r,D.w.values],1e-4))[g].mean()
for kd in ("lowe","high"):
    for h0,h1 in ((-36,-24),(-24,-12),(-12,-6),(-6,0),(0,4),(4,9),(9,15)):
        g=((a.kind==kd)&(a.h>=h0)&(a.h<h1)).values
        if g.sum()<300: continue
        print(kd,h0,h1,g.sum(),"| old mix "+" ".join(f"x{w}: {one(b,w,g):.3f}" for w in (.85,1,1.15,1.3)),"| stack "+" ".join(f"x{w}: {one(a,w,g):.3f}" for w in (.7,.85,1,1.15)))

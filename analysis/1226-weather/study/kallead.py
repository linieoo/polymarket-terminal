"""who leads whom, minute by minute on the recorded days: does Polymarket's middle price follow a move of Kalshi's chance, and the other way round?  kallead.py kind"""
import sys; KIND=sys.argv[1]; sys.argv=["x",KIND,".5","KLGA,KORD"]
from kalmoney import *
K=P; q=mid; X=X.assign(i=np.arange(len(X))); G={e:(g.t.values,g.i.values) for e,g in X.sort_values("t").groupby("ev")}; rows=[]
for e,(t,ix) in G.items():
    g=np.arange(t[0],t[-1],300); j=np.searchsorted(t,g,side="right")-1; good=(g-t[j])<=300; k=K[ix[j]]; m=q[ix[j]]; h=X.h.values[ix[j]]
    for a in range(12,len(g)-36):
        if not good[a] or not good[a-2] or not good[a-12] or not good[a+2]: continue
        for r in range(11):
            if .04<m[a,r]<.96: rows.append((e,h[a],r,k[a,r],m[a,r],k[a,r]-k[a-2,r],m[a,r]-m[a-2,r],k[a,r]-k[a-12,r],m[a,r]-m[a-12,r],*(m[a+f,r]-m[a,r] for f in (1,2,6,12,24,36)),*(k[a+f,r]-k[a,r] for f in (1,2,6,12,24,36))))
R=pd.DataFrame(rows,columns="ev h r k m dk2 dm2 dk12 dm12 m1 m2 m6 m12 m24 m36 k1 k2 k6 k12 k24 k36".split()); R["gap"]=R.k-R.m; R.to_pickle(f"kallead_{KIND}.pkl"); print(len(R),"rows",R.ev.nunique(),"markets")
def reg(y,x,g):
    A=np.column_stack([R[c].values for c in x]+[np.ones(len(R))])[g]; b,*_=np.linalg.lstsq(A,R[y].values[g],rcond=None); u=R[y].values[g]-A@b; ev=R.ev.values[g]; S=np.zeros((A.shape[1],)*2)
    for e in np.unique(ev): z=(A[ev==e]*u[ev==e,None]).sum(0); S+=np.outer(z,z)
    I=np.linalg.inv(A.T@A); se=np.sqrt(np.diag(I@S@I)); return " ".join(f"{c} {b[i]:+.2f}({b[i]/se[i]:+.1f})" for i,c in enumerate(x))
for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17)):
    g=((R.h>=h0)&(R.h<h1)).values
    if g.sum()<500: continue
    print(f"hours {h0}..{h1}: {g.sum()} rows")
    for f in (2,12,36): print(f"   Polymarket's next {5*f:3d} min:",reg(f"m{f}",["dk2","dm2","gap"],g),"  | Kalshi's:",reg(f"k{f}",["dk2","dm2","gap"],g))

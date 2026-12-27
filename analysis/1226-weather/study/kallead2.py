"""the same with half-hour medians on both sides (single thin offers make the middle jump): half hours, Polymarket's next 1, 2, 4 of them on the gap and on Kalshi's last move.  kallead2.py kind"""
import sys; KIND=sys.argv[1]; sys.argv=["x",KIND,".5","KLGA,KORD"]
from kalmoney import *
K=P; q=mid; X=X.assign(i=np.arange(len(X)),b=(X.t//1800).astype(int)); rows=[]
for e,g in X.groupby("ev"):
    B=sorted(g.b.unique()); med={b:(np.median(K[x.i.values],0),np.median(q[x.i.values],0),K[x.i.values[-1]],x.h.mean()) for b,x in g.groupby("b") if len(x)>=5}
    for b in B:
        if any(b+f not in med for f in (-2,-1,0,1,2,4)): continue
        for r in range(11):
            k,m=med[b][2][r],med[b][1][r]
            if .04<m<.96: rows.append((e,med[b][3],k,m,k-med[b-1][2][r],m-med[b-1][1][r],med[b-1][2][r]-med[b-2][2][r],*(med[b+f][1][r]-m for f in (1,2,4)),*(med[b+f][2][r]-k for f in (1,2,4))))
R=pd.DataFrame(rows,columns="ev h k m dk dm dk_1 m1 m2 m4 k1 k2 k4".split()); R["gap"]=R.k-R.m; print(KIND,len(R),"rows",R.ev.nunique(),"markets")
def reg(y,x,g):
    A=np.column_stack([R[c].values for c in x]+[np.ones(len(R))])[g]; b,*_=np.linalg.lstsq(A,R[y].values[g],rcond=None); u=R[y].values[g]-A@b; ev=R.ev.values[g]; S=np.zeros((A.shape[1],)*2)
    for e in np.unique(ev): z=(A[ev==e]*u[ev==e,None]).sum(0); S+=np.outer(z,z)
    I=np.linalg.inv(A.T@A); se=np.sqrt(np.diag(I@S@I)); return " ".join(f"{c} {b[i]:+.2f}({b[i]/se[i]:+.1f})" for i,c in enumerate(x))
for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17),(-14,13)):
    g=((R.h>=h0)&(R.h<h1)).values
    if g.sum()<200: continue
    print(f"hours {h0}..{h1}: {g.sum()} rows, usual gap {100*R.gap[g].abs().mean():.1f}c")
    for f in (1,2,4): print(f"   Polymarket's next {30*f:3d} min:",reg(f"m{f}",["dk","dm","gap"],g),"  | Kalshi's:",reg(f"k{f}",["dk","dm","gap"],g))

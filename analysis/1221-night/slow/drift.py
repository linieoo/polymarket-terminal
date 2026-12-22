"""After a signal of the calm rule (4c+ under our fair price), does the coin move against us in the slower markets too? Mean move in our direction in bp, clustered by market end; and in cents through the slope of our price. drift.py"""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowall, warnings; warnings.filterwarnings("ignore")
slowall.START="2026-08-31"; X={}; o={}
for kind,c,A,kw in pickle.load(open("seqtab.pkl","rb")):
    if kind in ("noon",): continue
    if c not in X: X[c]=slowall.Spot(c)
    e=A.f-A.q-.01*A.q*(1-A.q); k=(e>=.04)&(A.q>=.15)&(A.q<=.95)&(A.left>=3)&(A.left<=kw["hi"]); B=A[k]; B=B[~B.duplicated(["market","ts","yes"])]; t=B.ts.values.astype(float); s=np.where(B.yes,1.,-1.); T=B["T"].values.astype(float); x=X[c]; P0=x(t)
    r={L:s*np.log(x(np.minimum(t+L,T-5))/P0)*1e4 for L in (5,30,60,300)}; r["end"]=s*np.log(x(T-5)/P0)*1e4; r["H"]=B.H.values*100; o.setdefault((kind,c),[]).append(pd.DataFrame({**{str(a):b for a,b in r.items()},"T":T,"edge":100*e[k].reindex(B.index).values}))
def m_(D,col): w=D.groupby("T")[col].agg(["sum","size"]); m=w["sum"].sum()/w["size"].sum(); return f"{m:+6.2f} (t {m/(np.sqrt(((w['sum']-w['size']*m)**2).sum())/w['size'].sum()):+.1f})"
for (kind,c),v in o.items():
    D=pd.concat(v); print(f"{kind:15s} {c} {len(D):6d} signals gap {D.edge.mean():.1f}c | coin in our direction, bp, after "+" ".join(f"{L} s {m_(D,L)}" for L in ("5","30","60","300","end"))+f" | hedge result c a share {m_(D,'H')}",flush=True)

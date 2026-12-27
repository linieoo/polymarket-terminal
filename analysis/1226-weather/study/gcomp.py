"""three tests side by side: real trades (tape), assumed offers (price history plus half the usual spread) before 17 December, recorded books since.  gcomp.py gv_X.pkl"""
from gbook import *
import gtape, greal, gquote
CUT=dt.date(2026,12,17)
def load(src):
    D,PM,Q,q,P,W,T=gtape.tape(src,60); T["t"]="tape"; A=greal.bets(D,P,q,1); A["t"]="assumed"; B=gquote.bets(D,P,60); B["t"]="books"; c=["ev","mk","bet","c","p","g","won","e","h","kind","date","since","age","t"]; return D,pd.concat([T[c],A[A.date<CUT][c],B[c]],ignore_index=True)
def cell(x):
    if len(x)<12: return f"{'':>17s}"
    z=x.groupby("date").e.sum(); se=np.sqrt((z**2).sum())/len(x); return f"{100*x.e.mean():+5.1f}({x.e.mean()/se:+4.1f}){len(x):5d} "
def table(T,win,edges=(.03,.06,.1),extra=None,first=True):
    print(f"{'':34s}| {'tape old':>16s} | {'assumed old':>16s} | {'tape new':>16s} | {'books new':>16s}")
    for kind in ("high","lowe"):
        for h0,h1 in win:
            for nm,b in (("Yes",1),("No",0)):
                for e in edges:
                    g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)&(T.bet==b)&(T.g>=e)]; g=g.drop_duplicates(["t","ev","mk"]); L=[cell(g[(g.t=="tape")&(g.date<CUT)]),cell(g[g.t=="assumed"]),cell(g[(g.t=="tape")&(g.date>=CUT)]),cell(g[g.t=="books"])]
                    if any(x.strip() for x in L): print(f"{kind} {h0:4d}..{h1:3d} {nm:3s} edge {e:.2f}      | "+" | ".join(L))
if __name__=="__main__":
    D,T=load(ARG[1]); T.to_pickle(ARG[1].replace("gv_","gc_")); table(T,((-36,-24),(-24,-12),(-12,0),(0,3),(3,6),(6,8),(8,10),(10,12),(12,14),(14,16)))

"""pooled view of the bets: kind, side, hours, minutes since the news, edge; one bet a side of a range.  gpool.py FILE..."""
from gcomp import *
R=[(k,s) for k in ("high","lowe") for s in ("Yes","No")]
def go(T,win,sinces,edges):
    print(f"{'':42s}| {'tape old':>16s} | {'assumed old':>16s} | {'tape new':>16s} | {'books new':>16s}")
    for kind,nm in R:
        b=int(nm=="Yes")
        for h0,h1 in win:
            for a,z in sinces:
                for e in edges:
                    g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)&(T.bet==b)&(T.g>=e)&(T.since>=a)&(T.since<z)].drop_duplicates(["t","ev","mk"]); L=[cell(g[(g.t=="tape")&(g.date<CUT)]),cell(g[g.t=="assumed"]),cell(g[(g.t=="tape")&(g.date>=CUT)]),cell(g[g.t=="books"])]
                    if any(x.strip() for x in L): print(f"{kind} {nm:3s} {h0:3d}..{h1:3d} since {a:3d}-{z:3d} edge {e:.2f} | "+" | ".join(L))
if __name__=="__main__":
    for f in ARG[1:]:
        print("==",f); T=pd.read_pickle(f); go(T,((-36,-24),(-24,0),(0,8),(8,13)),((0,240),(0,30)),(.03,.05,.08))

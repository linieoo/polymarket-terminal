"""edge by minutes since Google's newest run came in, and by hour of the clock.  gsince.py gc_X.pkl"""
from gcomp import *
T=pd.read_pickle(ARG[1]); T["m"]=T.since
print(f"{'':34s}| {'tape old':>16s} | {'assumed old':>16s} | {'tape new':>16s} | {'books new':>16s}")
for kind in ("high","lowe"):
    for h0,h1 in ((-36,-24),(-24,0),(0,8),(8,13)):
        for nm,b in (("Yes",1),("No",0)):
            for e in (.04,):
                for a,z in ((0,15),(15,30),(30,60),(60,240)):
                    g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)&(T.bet==b)&(T.g>=e)&(T.m>=a)&(T.m<z)].drop_duplicates(["t","ev","mk"]); L=[cell(g[(g.t=="tape")&(g.date<CUT)]),cell(g[g.t=="assumed"]),cell(g[(g.t=="tape")&(g.date>=CUT)]),cell(g[g.t=="books"])]
                    if any(x.strip() for x in L): print(f"{kind} {h0:3d}..{h1:3d} {nm:3s} {a:3d}-{z:3d} min  | "+" | ".join(L))

"""short table: No and Yes on highs, some lows; each file one line a rule.  gsum.py FILE..."""
from gcomp import *
RULES=[("high","No",-24,13,0,240,.05),("high","No",-24,13,0,240,.08),("high","No",-24,13,0,30,.05),("high","No",-24,13,0,30,.08),("high","No",8,13,0,240,.05),("high","No",0,8,0,240,.05),("high","No",-24,0,0,240,.05),("high","Yes",8,13,0,240,.05),("high","Yes",8,13,0,240,.08),("high","Yes",0,13,0,30,.05),("high","Yes",-24,0,0,240,.05),("lowe","No",-36,-24,0,240,.05),("lowe","Yes",8,13,0,240,.05),("lowe","Yes",-24,0,0,240,.05),("lowe","No",-24,0,0,240,.05)]
F={f:pd.read_pickle(f) for f in ARG[1:]}
print(f"{'':50s}| {'tape old':>16s} | {'assumed old':>16s} | {'tape new':>16s} | {'books new':>16s}")
for kind,nm,h0,h1,a,z,e in RULES:
    for f,T in F.items():
        g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)&(T.bet==int(nm=="Yes"))&(T.g>=e)&(T.since>=a)&(T.since<z)].drop_duplicates(["t","ev","mk"]); L=[cell(g[(g.t=="tape")&(g.date<CUT)]),cell(g[g.t=="assumed"]),cell(g[(g.t=="tape")&(g.date>=CUT)]),cell(g[g.t=="books"])]; print(f"{kind} {nm:3s} {h0:3d}..{h1:3d} since {a:3d}-{z:3d} edge {e:.2f} {f[:-4]:8s}| "+" | ".join(L))

from base import *
from cmpm import probs, E, meta
D=pd.read_pickle("fcday.pkl"); MODS="best gfs ecmwf icon gem jma".split()
# bias-corrected forecast of each model alone (past errors only), sd from its own past errors
S={}
for k in ("mx","mn"):
    for m in range(6):
        for l in (0,1,2):
            e=D[k]-D[f"{k}_{m}_{l}"]; g=e.groupby(D.st); b=g.transform(lambda x:x.shift(2).ewm(halflife=15,min_periods=5).mean()); mu=D[f"{k}_{m}_{l}"]+b; sd=(e-b).groupby(D.st).transform(lambda x:x.shift(2).expanding(5).std()).clip(.5,3)
            S[k,m,l]={(s,d):(a,c) for s,d,a,c in zip(D.st,D.d,mu,sd) if np.isfinite(a) and np.isfinite(c)}
T=pd.read_pickle("trades.pkl"); cache={}
def P(ev,k,m,l):
    q=(ev,m,l)
    if q not in cache:
        x=S[k,m,l].get((meta.st[ev],meta.date[ev])); cache[q]=None if x is None else probs(np.array([x[0]]),np.array([x[1]]),np.array([ev]))[0]
    return cache[q]
for w in sys.argv[1:]:
    x=T[(T.wallet==w)&(T.h<2)&(T.c>.05)&(T.c<.95)]; x=x[x.date<=dt.date(2026,12,17)]
    if len(x)<50: print(w,"few"); continue
    r=[w,len(x),"price %.3f won %.3f"%(x.c.mean(),x.won.mean())]
    for l in (1,2,0):
        t=[]
        for m in range(6):
            v=[];y=[]
            for ev,mk,bet,c,kd in zip(x.ev,x.mk,x.bet,x.c,x.kind):
                p=P(ev,"mx" if kd=="high" else "mn",m,l)
                if p is not None: v.append((p[mk] if bet else 1-p[mk])-c)
            t.append(f"{MODS[m]} {100*np.mean(v):+.1f}")
        r.append(f"lead {l}: "+" ".join(t))
    print(*r,sep=" | ")

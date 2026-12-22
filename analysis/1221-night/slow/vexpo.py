"""How much does the limit on dollars per 1% move cost the last-hours bots? $20 a buy, one after another as they come"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings, re, slowlib; warnings.filterwarnings("ignore")
from vdog import O,N; from multi import buys; import vexit, hist
G={c:hist.Fix(c) for c in ("btc","eth")}
def strikes(c,ms):
    M,_=hist.load("n",c); d={}
    for s in ms:
        if s in M.index:
            l=(M.question[s] or "").lower(); k=slowlib.money(M.question[s] or ""); d[s]=(k[0],k[1]) if "between" in l and len(k)>=2 else (0.,k[0]) if ("less than" in l or "below" in l) else (k[0],np.inf)
    return d
MB=slowlib.markets()[["lo","hi"]]
def expo(c,P,yes,lohi):
    X=G[c].X; d=np.zeros(len(P)); e=1e-3
    for j,(m,T,ts,q,y) in enumerate(zip(P.market,P["T"],P.ts,P.q,yes)):
        lo,hi=lohi[m]; S=X(np.array([ts-1])); f=lambda s:G[c].value(np.array([float(ts)]),float(T),lo,hi,s)[0]; d[j]=(f(S*(1+e))-f(S*(1-e)))/(2*e)*.01*20/q*(1 if y else -1)
    return d
def limit(P,mx,mxusd):
    keep=np.zeros(len(P),bool); P=P.reset_index(drop=True); 
    for (T,c),g in P.groupby(["T","coin"]):
        op=[]                     # (closes at, exposure, usd)
        for i in g.sort_values("ts").index:
            r=P.loc[i]; op=[o for o in op if o[0]>r.ts]; net=sum(o[1] for o in op); a=net+r.d; 
            if sum(o[2] for o in op)+20>mxusd or (abs(a)>mx and abs(a)>=abs(net)): continue
            keep[i]=True; op.append((r.ts+r.hold*60,r.d,20))
    return P[keep]
for nm,k,dx in (("v4",dict(q0=.6,q1=.98,m=.02,gap=0,nmax=1,l0=15,l1=120),9),("v5",dict(q0=.3,q1=.95,m=.04,gap=600,nmax=5,l0=15,l1=175),0.)):
    R=[]
    for c in ("btc","eth"):
        for A in (O[c][1],N[c][0]):
            B=buys(A,**k); P=vexit.sell(A,B,dx,nxt=2 if dx<5 else 0); lh={m:tuple(MB.loc[m]) for m in B.market.unique() if m in MB.index}; lh.update({m:v for m,v in strikes(c,[m for m in B.market.unique() if m not in lh]).items()}); P["d"]=expo(c,P,B.yes.values,lh); P["coin"]=c; R.append(P)
    P=pd.concat(R); print(nm,"dollars per 1% of one $20 buy: quartiles",P.d.abs().quantile([.1,.25,.5,.75,.9]).round(1).tolist())
    for mx,mu in ((2,160),(10,160),(20,160),(40,200),(60,200),(100,300),(999,999)): Q=limit(P,mx,mu); print(f"{nm} limit {mx} / ${mu}:",vexit.ev([Q]).replace("$50","$50 a buy"),flush=True)

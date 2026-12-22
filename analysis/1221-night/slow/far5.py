"""Limit orders far from the end, on all trades of takers: bids MB under our corrected price on both sides (filled when somebody sold at least a tick lower), offers YB over it, and the taker's rule of far3.py (M1, Y1). One order a side.
far5.py '{"kinds":["hit"],"h0":0,"h1":2000,"mb":0.04,"yb":0.02,"m1":0.02,"y1":0.01,"rq":3,"usd":20}' ..."""
import sys, json; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, adjb, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
from calm2 import later
def one(kind,c,o):
    A=pd.read_pickle(f"far/{kind}-{c}.pkl"); B3=pd.read_pickle(f"far/{kind}-{c}-3.pkl"); assert (A.ts.values==B3.ts.values).all(); A["f3"]=B3.f.values; A=A.sort_values("ts",kind="stable").reset_index(drop=True); A["yes"]=A.yes.astype(bool); W=o.get("W",3600.); g=adjb.base(A,W=W,skip=3,nmin=o.get("nmin",3)); ok=np.isfinite(g); lam=o.get("lam",1.); g=lam*np.nan_to_num(g); f=np.clip(A.f.values-g,.001,.999); fm=np.clip((A.f3.values if o.get("rq",3)==3 else A.f.values)-g,.001,.999); q=A.q.values; fr=A.fee.fillna(.01).values; fee=fr*q*(1-q); H=A.left.values/60; usd=o.get("usd",20.); q0,q1=o.get("q0",.05),o.get("q1",.95); inn=ok&(H>=o.get("h0",2))&(H<o.get("h1",170)); L=o.get("late",0)
    M,ts,yes,sz,ev=A.market.values,A.ts.values,A.yes.values,A["size"].values,A.event.values; won=A.won.values.astype(float); m1,mb,y1,yb=o.get("m1"),o.get("mb"),o.get("y1",.01),o.get("yb")
    tk=inn&(f-q-fee>=m1)&(q>=.1)&(q<=q1) if m1 is not None else np.zeros(len(A),bool); ex=ok&(f-q-fee>=-y1) if y1 is not None else np.zeros(len(A),bool)
    if L: tk=tk&later(M,yes,ts,tk,2.); ex=ex&later(M,yes,ts,ex,2.)
    bid=np.floor((1-fm-(mb or 0))*100+1e-6)/100; mk=inn&(1-q<=bid-.01+1e-9)&(bid>=q0)&(bid<=q1) if mb is not None else np.zeros(len(A),bool)   # he bought s at q = sold the other side at 1-q
    off=np.ceil((fm+(yb or 0))*100-1e-6)/100; so=ok&(q>=off+.01-1e-9)&(off<=.99) if yb is not None else np.zeros(len(A),bool)
    pos={}; last={}; R=[]
    for i in np.nonzero(tk|ex|mk|so)[0]:
        m,s=M[i],bool(yes[i]); left=sz[i]
        if ex[i]:
            p=pos.get((m,not s))
            if p and p[0]>1e-6: x=min(p[0],left); g_=x*(1-q[i]-fee[i])-x*won_of(won[i],True); p[1]*=1-x/p[0]; p[0]-=x; R.append((ts[i],ev[i],0.,x*(1-q[i]-fee[i]-(1-won[i])),"sold to bid")); continue
        if so[i]:
            p=pos.get((m,s))
            if p and p[0]>1e-6: x=min(p[0],left); p[1]*=1-x/p[0]; p[0]-=x; R.append((ts[i],ev[i],0.,x*(off[i]-won[i]),"offer")); continue
        if mk[i]:
            k=(m,not s); p=pos.get(k); b=bid[i]; x=min((usd-(p[1] if p else 0.))/b,left)
            if x*b>=1:
                if p is None: p=pos[k]=[0.,0.]
                p[0]+=x; p[1]+=x*b; R.append((ts[i],ev[i],x*b,x*((1-won[i])-b),"bid")); continue
        if tk[i] and ts[i]>=last.get(m,-1e12)+60:
            k=(m,s); p=pos.get(k); x=min((usd-(p[1] if p else 0.))/q[i],left)
            if x*q[i]>=1:
                if p is None: p=pos[k]=[0.,0.]
                p[0]+=x; p[1]+=x*(q[i]+fee[i]); last[m]=ts[i]; R.append((ts[i],ev[i],x*q[i],x*(won[i]-q[i]-fee[i]),"took"))
    return pd.DataFrame(R,columns=["ts","ev","put","raw","how"]).assign(kind=kind,coin=c)
def won_of(w,flip): return 1-w if flip else w
def run(o):
    P=pd.concat([one(k,c,o) for k in o["kinds"] for c in o.get("coins",("btc","eth"))]); T0=pd.Timestamp("2026-10-31").timestamp(); wk=P.groupby(((P.ts-T0)//(7*86400)).astype(int)).raw.sum(); er=P.groupby("ev").raw.sum(); n=P.groupby("how").size()/51; put=P.put.sum()/51; r=P.raw.sum()/51; h=P[P.ts>=pd.Timestamp("2026-12-15").timestamp()].raw.sum()/6
    return f"{json.dumps(o)[1:-1]:118s} "+" ".join(f"{k} {v:.0f}" for k,v in n.items())+f" a day, ${put:.0f} | plain {r:+6.1f} = {100*r/max(put,1e-9):+5.1f}% (t {er.sum()/((er**2).sum())**.5:+.1f}) | weeks "+" ".join(f"{x:+.0f}" for x in wk/7)+f" | since 15 Dec {h:+.0f}"
if __name__=="__main__":
    J=[json.loads(x) for x in sys.argv[1:]]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(run,J): print(r,flush=True)

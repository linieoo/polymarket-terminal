"""Live result of the slow bots without the coins' direction: every bot's position in every market, second by second along the tape, hedged with the tape's own slope. livefree.py [HHMM from] [bots]"""
import sys, gzip, json, collections, numpy as np, pandas as pd, tape, endval
from tape import kind, deltas, end_of
R=[json.loads(l) for l in gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt")]; day=pd.Timestamp("2026-12-22",tz="UTC").timestamp(); a=sys.argv[1] if len(sys.argv)>1 else "0433"; t0=day+int(a[:2])*3600+int(a[2:])*60; only=sys.argv[2].split(",") if len(sys.argv)>2 and sys.argv[2]!="all" else None
tape.vols(); M=tape.load(); F=collections.defaultdict(list); S={}; HOW=sys.argv[3] if len(sys.argv)>3 else 'result'; EV=endval.ends(M,HOW)[0] if HOW!='fair' else {}
for r in R:
    if r["type"]=="fill" and r["ts"]/1000>=t0: F[r["bot_id"],r["slug"]].append((r["ts"]/1000,1 if r["asset"]==r["market_info"]["yes"] else 0,1 if r["side"]=="BUY" else -1,r["price_u"]/1e6,r["size_u"]/1e6,float(r.get("fee") or 0),r.get("liquidity"),r.get("source")))
out=[]
for (b,k),f in F.items():
    if only and b not in only or k not in M: continue
    A=M[k]; t,Sp,fv,bid,bu,ask,au=A.T; dl=deltas(t,Sp,fv,k); step=np.r_[0,dl[:-1]*np.diff(np.log(Sp))]; f=sorted(f); pos=np.zeros(len(t)); cash=0.; put=0.; q={1:0.,0:0.}
    for ts,y,s,p,n,fee,li,so in f:
        cash-=s*p*n+fee; q[y]+=s*n; put+=p*n if s>0 else 0; j=np.searchsorted(t,ts); pos[j:]+=s*n*(1 if y else -1)
    if min(q.values())<-1e-6: continue  # bought before the start
    hedge=(np.r_[0,pos[:-1]]*step).sum(); last=fv[-1]; done=t[-1]>=end_of(k)-60; last=EV.get(k,last) if EV else float(round(last)) if done and min(last,1-last)<.1 else last; raw=cash+q[1]*last+q[0]*(1-last); co,kd=kind(k); out.append((b,co,kd,k,end_of(k),sum(1 for x in f if x[2]>0),put,raw,raw-hedge,done))
P=pd.DataFrame(out,columns=["bot","coin","kind","slug","T","buys","put","raw","free","done"])
def ln(nm,g):
    e=g.groupby("T").free.sum(); print(f"{nm:20s} {g.buys.sum():4d} buys in {len(g):3d} markets ${g.put.sum():6.0f} | raw {g.raw.sum():+7.1f} | direction-free {g.free.sum():+7.1f} = {100*g.free.sum()/max(g.put.sum(),1):+5.1f}% (t {e.sum()/max((e**2).sum()**.5,1e-9):+.1f})")
if __name__=="__main__":
    print("tape to",pd.to_datetime(max(v[-1,0] for v in M.values()),unit="s"))
    for b,g in P.groupby("bot"):
        ln(b,g)
        if g.kind.nunique()>1 or g.coin.nunique()>1:
            for (kd,co),h in g.groupby(["kind","coin"]): ln(f"    {kd} {co}",h)

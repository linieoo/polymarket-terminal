"""the bots' own settings on the real trades of the past (what a taker got, we would have got; Kalshi's price a minute old)"""
import pandas as pd,numpy as np
A=pd.read_pickle("near.pkl"); A=A[A.near<1.5]; A=A[A.won.notna()&(A.ts<A.close)&(A.k!="KXRT-BYA")&A.g.isin(["rain","gas","ships","shippeak","rotten"])].copy(); A["day"]=pd.to_datetime(A.ts,unit="s").dt.floor("D")
DOUBT=dict(rain=.01,gas=.01); fee=A.fee; N=(A.close.max()-A.ts.min())/86400
def run(kinds,edge=.04,usd=20.,shares=200.,event=200.,last=0.,sure=0,bank=1000.):
    x=A[A.g.isin(kinds)&(A.high-A.low<=.1)&(A.c>=.02)&(A.c<=.97)&(A.ts<A.end-300)]; f=(x.fs if sure else x.f)*(1-x.g.map(DOUBT).fillna(0)); x=x.assign(edge=f-x.c-x.fee); x=x[x.edge>=edge].sort_values("ts")
    if last: x=x[x.ts>x.end-3600*last]
    spent,had,ev,out,cash,due={}, {}, {}, [],bank,[]
    import heapq
    for r in x.itertuples():
        while due and due[0][0]<=r.ts: cash+=heapq.heappop(due)[1]
        k=(r.slug,r.l,r.yes); cost=r.c+r.fee; u=min(usd-spent.get(k,0),(shares-had.get(k,0))*cost,event-ev.get(r.slug,0),cash,r.size*cost)
        if u<5*cost: continue
        n=u/cost; spent[k]=spent.get(k,0)+u; had[k]=had.get(k,0)+n; ev[r.slug]=ev.get(r.slug,0)+u; cash-=u; heapq.heappush(due,(max(r.close,r.end)+(3 if r.g[:4]=="ship" else .5)*86400,n*r.won)); out.append((r.g,r.slug,k,r.ts,r.close,n,u,n*r.won-u))
    return pd.DataFrame(out,columns="g slug side ts close n usd pn".split())
def show(name,b):
    first=b.ts.min(); days=(b.close.max()-first)/86400; e=b.groupby("slug").pn.sum(); s=b.groupby("side").agg(u=("usd","sum"),p=("pn","sum")); w=s[s.p>0]; l=s[s.p<=0]; wk=b.groupby(((b.close-1787000000)//(7*86400))).pn.sum(); cum=b.sort_values("close").pn.cumsum(); dd=(cum-cum.cummax()).min()
    print(f"{name:26s} {days:4.0f} days, {len(s):4d} bets, ${b.usd.sum():6.0f}, {b.pn.sum():+7.0f} ({100*b.pn.sum()/b.usd.sum():+4.0f}%), ${b.pn.sum()/days:+6.2f} a day, won {100*len(w)/len(s):.0f}% win {w.p.mean():+.0f} loss {l.p.mean():+.0f}, events {len(e)} up {(e>0).sum()} down {(e<0).sum()} t {e.mean()/e.std()*len(e)**.5:.1f}, weeks up {(wk>0).sum()} down {(wk<=0).sum()}, deepest fall {dd:.0f}")
if __name__=="__main__":
    F=["rain","gas","ships","shippeak","rotten"]; S=["ships","shippeak"]
    show("q1 rain 4c",run(["rain"])); show("q2 gas 4c",run(["gas"])); show("q3 films 4c",run(["rotten"])); show("q4 ships 4c last 140 h",run(S,last=140,event=150)); show("   ships 4c always",run(S,event=150))
    show("q5 all 2c",run(F,edge=.02,event=100)); show("   all 4c",run(F,event=100)); show("q6 all 4c $50",run(F,usd=50,shares=500,event=200)); show("   all 7c $50",run(F,edge=.07,usd=50,shares=500,event=200)); show("q7 all sure 2c",run(F,edge=.02,event=100,sure=1)); show("   all sure 4c",run(F,edge=.04,event=100,sure=1))

import sys,heapq; sys.path.insert(0,"/home/user/lead")
from run17 import *
B=pd.read_pickle("/home/user/spec/Ball.pkl"); B["skill"]=(B.tp+B.to+B.tf)/3; END=EV.set_index("ev").end
def opts(sk=2.,n=10,wait=30,window=86400,delta=.03,stake=20.,hours=None,target=9.,due=999.,kinds=None,opp=True):
    s=B[(B.skill>sk)&(B.ON>=n)&(B.bought==1)]
    if kinds: s=s[s.cat.isin(kinds)]
    f=fills(s,wait,window,delta,stake,stake*10,whole=False,opp=opp); f=f[(f.stake>=1)&((f.ev.map(END)-f.ts_f)/DAY<=due)]
    f=sold(f,hours if hours else 1e9,target) if hours or target<9 else f.assign(when=f.ev.map(done)); f["cost"]=f.stake*(1+f.fee_f/f.c_f); return f.sort_values("ts_f")
def run(f,bank=1000.,per_event=100.,name=""):
    """one balance: buys in order of time while there is cash; money comes back at the sale or the end"""
    cash,back,held,log=bank,[],{},[]; eq=bank; 
    for r in f.itertuples():
        while back and back[0][0]<=r.ts_f: t,c,ev,cost,pn=heapq.heappop(back); cash+=c; held[ev]-=cost; log.append((t,pn))
        cost=min(r.cost,cash,per_event-held.get(r.ev,0.))
        if cost<1: continue
        k=cost/r.cost; cash-=cost; held[r.ev]=held.get(r.ev,0.)+cost; heapq.heappush(back,(r.when,cost+r.pn*k,r.ev,cost,r.pn*k))
    while back: t,c,ev,cost,pn=heapq.heappop(back); cash+=c; log.append((t,pn))
    L=pd.DataFrame(log,columns=["t","pn"]).sort_values("t"); days=(L.t.max()-L.t.min())/DAY; c=L.pn.cumsum(); dd=(c.cummax()-c).max(); w=L.groupby(L.t//(7*DAY)).pn.sum(); cut=1789732800.
    print(f"  {name:44s} {len(L):5d} of {len(f):5d} buys, ${L.pn.sum():+6.0f} = ${L.pn.sum()/days:+5.1f} a day (till 18 Sep {L[L.t<=cut].pn.sum()/((cut-L.t.min())/DAY):+5.1f}, since {L[L.t>cut].pn.sum()/((L.t.max()-cut)/DAY):+5.1f}), worst fall ${dd:.0f}, weeks up {(w>0).sum()}/{len(w)}, won {100*(L.pn>0).mean():.0f}%"); return L
if __name__=="__main__":
    for name,kw in {"skill 2, $20, hold":{}, "due within 30 days":dict(due=30),"due within 14 days":dict(due=14),"due within 7 days":dict(due=7),"due within 3 days":dict(due=3),
                    "sold after 24 h":dict(hours=24),"sold after 48 h":dict(hours=48),"sold 10c up, else held, due 30 d":dict(target=.1,due=30),"sold 10c up or after 48 h":dict(hours=48,target=.1),"sold 5c up or after 48 h":dict(hours=48,target=.05),
                    "$50, due within 7 days":dict(stake=50.,due=7),"$50 sold after 24 h":dict(stake=50.,hours=24),"$100 sold after 24 h":dict(stake=100.,hours=24),"$10, skill 1.25, 5+ questions, due 14 d":dict(sk=1.25,n=5,stake=10.,due=14),"skill 1.25 sold after 24 h":dict(sk=1.25,n=5,hours=24),"skill 2.5, due 30 d":dict(sk=2.5,due=30),
                    "at most their price, due 30 d":dict(delta=0.,due=30),"5c cheaper, due 30 d":dict(delta=-.05,due=30),"first hour only, due 30 d":dict(window=3600,due=30),"first hour only, sold after 24 h":dict(window=3600,hours=24),
                    "economy, due 30 d":dict(kinds=["economy","rankings"],due=30),"tv, charts, films, due 30 d":dict(kinds=["tv","charts","films","culture"],due=30),"mentions and tweets, due 30 d":dict(kinds=["mentions","tweets"],due=30),"world, politics, elections, due 30 d":dict(kinds=["world","politics","elections","polls"],due=30)}.items(): run(opts(**kw),per_event=100. if kw.get("stake",20)<=20 else kw["stake"]*3,name=name)

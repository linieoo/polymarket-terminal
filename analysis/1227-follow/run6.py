import sys; sys.path.insert(0,"/home/user/lead")
from run3 import *
e=EV.set_index("ev")
def first(sig):
    f=sig[(sig.c>=.03)&(sig.c<=.95)].sort_values("ts").drop_duplicates(["ev","mk","side"])[["ev","mk","side","ts","c","won","fee","w","n","tp","tr","P","U","usd"]].copy(); f["cat"]=f.ev.map(e.cat); return f
KEY=["ev","mk","side"]
def limit(f,T,delta,wait=5,window=24,stake=20.,most=200.,lo=.03,hi=.95):
    """buy at the first later trade of someone else on that side that costs at most their price + DELTA, from WAIT minutes to WINDOW hours after"""
    if "t" not in limit.__dict__ or limit.src is not f:
        t=T[T.ev.isin(f.ev.unique())][KEY+["ts","c","fee","w"]].merge(f[KEY+["ts","c","w"]].rename(columns=dict(ts="ts0",c="c0",w="w0")),on=KEY); limit.t=t[(t.ts>t.ts0)&(t.w!=t.w0)&(t.ts<t.ts0+72*3600)].sort_values("ts"); limit.src=f
    t=limit.t; x=t[(t.ts>=t.ts0+60*wait)&(t.ts<t.ts0+3600*window)&(t.c<=t.c0+delta+1e-6)&(t.c>=lo)&(t.c<=hi)].drop_duplicates(KEY); r=f.merge(x[KEY+["ts","c","fee"]].rename(columns=dict(ts="ts_f",c="c_f",fee="fee_f")),on=KEY); r["stake"]=np.minimum(stake,most*r.c_f); r["pn"]=r.stake*(r.won-r.c_f-r.fee_f)/r.c_f; r["own"]=np.minimum(stake,most*r.c)*(r.won-r.c-r.fee)/r.c; return r
def say(name,r):
    q=r.groupby("ev").pn.sum(); h=r.ts>r.ts.median(); p=lambda d:100*d.pn.sum()/d.stake.sum(); w=r.pn.groupby(r.ts//(7*DAY)).sum()
    print(f"  {name:26s} {len(r):6d} buys {len(q):5d} q, they {r.c.mean():.3f} we {r.c_f.mean():.3f}, they {100*r.own.sum()/r.stake.sum():+5.1f}% we {p(r):+5.1f}% (halves {p(r[~h]):+5.1f} {p(r[h]):+5.1f}) ${r.pn.sum():+7.0f}, t {q.mean()/q.std()*len(q)**.5:+.1f} by question {w.mean()/w.std()*len(w)**.5:+.1f} by week")
if __name__=="__main__":
    good=first(S[(S.n>=15)&(S.tp>2)&(S.P>300)&(S.bought==1)]); rng=np.random.default_rng(1); c=S[(S.n>=15)&S.tp.between(-1.5,.5)&(S.bought==1)]; ctrl=first(c); bad=first(S[(S.n>=15)&(S.tp<-1.5)&(S.bought==1)])
    for name,f in (("specialists",good),("ordinary wallets with 15+ questions",ctrl),("steady losers",bad)):
        print("==",name,len(f),"signals")
        for W in (1,6,24):
            for d in (-.1,-.05,-.02,0,.01,.03,.06,1): say(f"at most {d*100:+4.0f}c, {W} h",limit(f,T,d,5,W))

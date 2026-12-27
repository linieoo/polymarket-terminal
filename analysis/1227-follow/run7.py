import sys; sys.path.insert(0,"/home/user/lead")
from run6 import *
done=e.done
def fill(f,T,delta,wait=5,window=24,stake=20.,most=200.,lo=.03,hi=.95):
    """as limit(), but buys no more than others really bought at that price or lower in the window, piece by piece"""
    t=T[T.ev.isin(f.ev.unique())][KEY+["ts","c","fee","w","usd"]].merge(f[KEY+["ts","c","w"]].rename(columns=dict(ts="ts0",c="c0",w="w0")),on=KEY); t=t[(t.w!=t.w0)&(t.ts>=t.ts0+60*wait)&(t.ts<t.ts0+3600*window)&(t.c<=t.c0+delta+1e-6)&(t.c>=lo)&(t.c<=hi)].sort_values(KEY+["ts"],kind="stable")
    t["sh"]=t.usd/t.c; g=t.groupby(KEY); t["cu"]=g.usd.cumsum(); t["cs"]=g.sh.cumsum(); t["take"]=np.minimum(np.minimum(t.usd,(stake-(t.cu-t.usd)).clip(lower=0)),((most-(t.cs-t.sh)).clip(lower=0))*t.c); t=t[t["take"]>0]; t["shares"]=t["take"]/t.c; t["cost"]=t["take"]+t.shares*t.fee
    x=t.groupby(KEY).agg(stake=("take","sum"),shares=("shares","sum"),cost=("cost","sum"),ts_f=("ts","first"),pieces=("ts","size")).reset_index(); r=f.merge(x,on=KEY); r["c_f"]=r.stake/r.shares; r["pn"]=r.shares*r.won-r.cost; r["own"]=np.minimum(stake,most*r.c)*(r.won-r.c-r.fee)/r.c; r["days"]=(r.ev.map(done)-r.ts_f)/DAY; return r
def cap(r):
    """most and average money bound at once"""
    a=np.r_[r.ts_f,r.ev.map(done)]; b=np.r_[r.cost,-r.cost]; o=np.argsort(a); a,b=a[o],np.cumsum(b[o]); return (b[:-1]*np.diff(a)).sum()/(a[-1]-a[0]),b.max()
if __name__=="__main__":
    good=first(S[(S.n>=15)&(S.tp>2)&(S.P>300)&(S.bought==1)])
    for st,m in ((20,200),(50,500),(100,1000)):
        for W in (1,24):
            r=fill(good,T,.03,5,W,st,m); a,b=cap(r); q=r.groupby("ev").pn.sum(); d=(r.ts.max()-r.ts.min())/DAY; print(f"${st} {W:2d} h: {len(r)} buys, average ${r.stake.mean():.1f} filled, {100*r.pn.sum()/r.stake.sum():+.1f}%, ${r.pn.sum():.0f} = ${r.pn.sum()/d:.1f} a day, t {q.mean()/q.std()*len(q)**.5:.1f}, money bound average ${a:.0f}, most ${b:.0f}, held {r.days.median():.1f} days (mean {r.days.mean():.0f})")
    for W in (1,24):
        r=fill(good,T,.03,5,W); print("== by kind, +3c,",W,"h"); 
        for k,x in r.groupby("cat"):
            if len(x)>20: say(k,x)
    r=fill(good,T,.03,5,24); r["m"]=pd.to_datetime(r.ts,unit="s").dt.strftime("%Y-%m"); print(r.groupby("m").agg(n=("pn","size"),q=("ev","nunique"),st=("stake","sum"),pn=("pn","sum"),days=("days","median")).assign(pct=lambda d:100*d.pn/d.st).round(1).to_string())
    for a,b in ((-9e9,2),(2,7),(7,30),(30,90),(90,9e9)): say(f"held {a:.0f} to {b:.0f} days",r[(r.days>a)&(r.days<=b)])

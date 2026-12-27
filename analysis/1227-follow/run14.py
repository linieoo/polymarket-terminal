import sys; sys.path.insert(0,"/home/user/lead")
from run13 import *
tm=T[KEY+["ts","c","fee","w","usd"]].sort_values(KEY+["ts"],kind="stable"); kt=K(tm); tt,tc,tf,tw,tu=tm.ts.to_numpy(),tm.c.to_numpy(),tm.fee.to_numpy(),tm.w.to_numpy(),tm.usd.to_numpy()
def fills(Sg,wait=300,window=86400,delta=.03,stake=20.,most=200.,lo=.03,hi=.95,opp=True,whole=True):
    """first fill of a side after any skilled signal: next other wallet's trade at most DELTA dearer than the signal, WAIT to WINDOW seconds later; real sizes when WHOLE is False"""
    s=Sg.sort_values("ts"); ks=s.k.to_numpy(); L=np.searchsorted(kt,ks,"left"); H=np.searchsorted(kt,ks,"right"); at,ac,aw=s.ts.to_numpy("float64"),s.c.to_numpy(),s.w.to_numpy(); R=[]
    for i in range(len(s)):
        a=L[i]+np.searchsorted(tt[L[i]:H[i]],at[i]+wait,"left"); b=L[i]+np.searchsorted(tt[L[i]:H[i]],at[i]+window,"left")
        if a>=b: continue
        z=a+np.flatnonzero((tc[a:b]<=ac[i]+delta+1e-6)&(tw[a:b]!=aw[i])&(tc[a:b]>=lo)&(tc[a:b]<=hi))
        if not len(z): continue
        if whole: st=min(stake,most*tc[z[0]]); sh=st/tc[z[0]]; fe=sh*tf[z[0]]
        else:
            cu=np.minimum(np.cumsum(tu[z]),stake); x=np.diff(np.r_[0.,cu]); y=x/tc[z]; cs=np.minimum(np.cumsum(y),most); y=np.diff(np.r_[0.,cs]); st=(y*tc[z]).sum(); sh=y.sum(); fe=(y*tf[z]).sum()
        R.append((i,tt[z[0]],st/sh,fe/sh,st))
    r=s.iloc[[x[0] for x in R]].drop(columns=["c_f","fee_f","ts_f","stake","pn"]).copy(); r["ts_f"],r["c_f"],r["fee_f"],r["stake"]=[np.array([x[j] for x in R]) for j in (1,2,3,4)]; r["pn"]=r.stake*(r.won-r.c_f-r.fee_f)/r.c_f; r=counts(r,Sg)
    if opp: r=r[r.opp==0]
    return r.sort_values("ts_f").drop_duplicates("k")
def one(name,r):
    if len(r)<10: print(name,len(r)); return
    cut=1789732800.; q=r.groupby("ev").pn.sum(); w=r.groupby(r.ts_f//(7*DAY)).pn.sum(); d=(r.ts_f.max()-r.ts_f.min())/DAY; r=r.assign(cost=r.stake*(1+r.fee_f/r.c_f)); a,b=cap(r); p=lambda x:100*x.pn.sum()/x.stake.sum(); print(f"  {name:30s} {len(r):6d} buys {len(q):5d} q, they {r.c.mean():.3f} we {r.c_f.mean():.3f}, ${r.stake.mean():.0f} each, {p(r):+5.1f}% (early {p(r[r.ts<=cut]):+5.1f} late {p(r[r.ts>cut]):+5.1f}) ${r.pn.sum()/d:+6.1f} a day, t {q.mean()/q.std()*len(q)**.5:+.1f}/{w.mean()/w.std()*len(w)**.5:+.1f}, weeks up {(w>0).sum()}/{len(w)}, bound ${a:.0f} (most {b:.0f})")
if __name__=="__main__":
    Sg=A0[(A0.skill>1.75)&(A0.ON>=10)&(A0.bought==1)]; print("signals",len(Sg))
    print("wait and window"); 
    for w,W in ((1,3600),(30,3600),(60,3600),(300,3600),(900,3600),(60,6*3600),(300,6*3600),(60,86400),(300,86400),(3600,86400),(300,3*86400),(300,7*86400)): one(f"from {w} s to {W/3600:.0f} h",fills(Sg,w,W))
    print("limit"); 
    for d in (-.05,-.02,0.,.01,.02,.03,.05,.08,1.): one(f"at most {100*d:+.0f}c",fills(Sg,300,86400,d))
    print("real sizes"); 
    for s,m in ((20,200),(50,500),(100,1000),(200,2000)): one(f"${s}",fills(Sg,300,86400,.03,s,m,whole=False))
    print("skill and questions before")
    for sk in (1.,1.25,1.5,1.75,2.,2.25,2.5,3.):
        for n in (5,10,20): one(f"skill>{sk} n>={n}",fills(A0[(A0.skill>sk)&(A0.ON>=n)],300,86400))

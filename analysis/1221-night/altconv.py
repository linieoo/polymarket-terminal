"""5-minute windows of Ether, Solana, XRP (fee 0.01) and Bitcoin (0.05): buy a side `m` under the model's price, sell at the next price somebody sold at, 2+ s after the market pays fair + d; else held to the end"""
import sys; sys.path[:0]=["/home/user/audit/work"]; import numpy as np, pandas as pd, inspect, altz, warnings; warnings.filterwarnings("ignore")
src=inspect.getsource(altz.build).replace("t = np.arange(E - 240, E - 5)","t = np.arange(E - 292, E - 5)"); ns=dict(altz.__dict__); exec(src,ns); build=ns["build"]
def prep(coin):
    spot,tw,bi,T=altz.load_btc() if coin=="btc" else altz.load_alt(coin); R=build(spot,tw,bi); R["fu"]=altz.t5(R.z); T=T.drop_duplicates() if coin!="btc" else T; T=T[T.start.isin(set(R.start.unique()))].copy(); T["ts"]=T.ts.astype(int); return R,T
def table(R,T,age):
    J=T.assign(sec=T.ts-age).merge(R[["start","sec","left","fu","up"]],on=["start","sec"]).sort_values(["start","ts"],kind="stable"); J["f"]=np.where(J.up_buy==1,J.fu,1-J.fu); J["won"]=np.where(J.up_buy==1,J.up,1-J.up).astype(float); return J
def run(J,fee,m,q0,q1,l0,l1,gap,nmax,d=0.,nxt=2,wait=2,minl=8,hold=False):
    st=J.start.values; s=np.r_[0,np.nonzero(st[1:]!=st[:-1])[0]+1,len(st)]; ts=J.ts.values; y=J.up_buy.values; q=J.p.values; f=J.f.values; left=J.left.values; won=J.won.values; usd=q*J["size"].values; e=f-q-fee*q*(1-q); cand=(e>=m)&(e<.25)&(q>=q0)&(q<=q1)&(left>=l0)&(left<=l1)&(usd>=5); out=[]
    for a,b in zip(s[:-1],s[1:]):
        c=np.nonzero(cand[a:b])[0]+a; last=-1e9; n=0
        for i in c:
            if n>=nmax or ts[i]<last+gap: continue
            last=ts[i]; n+=1; cost=q[i]+fee*q[i]*(1-q[i]); got=won[i]; sold=0; hd=left[i]
            if not hold:
                j=np.arange(i+1,b); sd=y[j]!=y[i]; pm=1-q[j]; net=pm-fee*pm*(1-pm); worth=1-f[j]; h=np.nonzero(sd&(ts[j]>=ts[i]+wait)&(left[j]>=minl)&(net>=worth+d))[0]
                if len(h):
                    k=np.nonzero(sd&(ts[j]>=ts[j[h[0]]]+nxt)&(left[j]>=2))[0]
                    if len(k): got=net[k[0]]; sold=1; hd=ts[j[k[0]]]-ts[i]
            out.append((st[i],ts[i],q[i],got-cost,sold,hd,left[i]))
    return pd.DataFrame(out,columns=["start","ts","q","pnl","sold","hold","left"])
def ev(P,nm):
    if len(P)<30: return print(nm,len(P),"buys")
    r=P.pnl/P.q; w=r.groupby(P.start).agg(["sum","size"]); m0=r.mean(); t=m0/(np.sqrt(((w["sum"]-w["size"]*m0)**2).sum())/len(P)); days=(P.ts.max()-P.ts.min())/86400; mid=P.start.median(); D=(50*r).groupby(P.ts//86400).sum()
    print(f"{nm:44s} {len(P)/days:5.0f}/day price {P.q.mean():.2f} sold {P.sold.mean():.2f} hold {P.hold.mean():4.0f} s {100*m0:+.2f}% (t {t:+.1f}) halves {100*r[P.start<mid].mean():+.1f}/{100*r[P.start>=mid].mean():+.1f} | $50: {50*r.sum()/days:+.0f}/day, days",D.round(0).astype(int).tolist(),flush=True)
if __name__=="__main__":
    for coin in sys.argv[1:]:
        fee=.05 if coin=="btc" else .01; R,T=prep(coin); print("==",coin,R.start.nunique(),"windows",len(T),"trades $",round((T.p*T["size"]).sum()))
        for age in (1,2,3):
            J=table(R,T,age)
            for nm,k in {"fav 3c hold":dict(m=.03,q0=.5,q1=.97,hold=True),"fav 3c":dict(m=.03,q0=.5,q1=.97),"both 3c":dict(m=.03,q0=.1,q1=.97),"both 5c":dict(m=.05,q0=.1,q1=.97),"both 8c":dict(m=.08,q0=.1,q1=.97)}.items(): ev(run(J,fee,l0=15,l1=285,gap=30,nmax=5,**k),f"{coin} age {age} {nm}")

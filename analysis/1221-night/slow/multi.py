"""More than one buy in an hourly window: spacing, number, side; old series (made for) and new series (check)"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, pickle, warnings; warnings.filterwarnings("ignore")
OLD=pd.read_pickle("oos-h-btc.pkl"); NEW=pickle.load(open("hc.pkl","rb"))
def buys(A,gap,nmax,l0,l1,q0,q1,m,same=False,um=None):
    X=A[(A.left>=l0)&(A.left<=l1)&(A.q>=q0)&(A.q<=q1)&(A.edge>=np.where(A.q>=.5,m,um if um is not None else m))&(A.edge<.15)&(A["size"]*A.q>=5)].sort_values(["market","ts"],kind="stable"); mk=X.market.values; ts=X.ts.values; y=X.yes.values; keep=np.zeros(len(X),bool); cur=None
    for i in range(len(X)):
        if mk[i]!=cur: cur,last,n,sd=mk[i],-1e12,0,None
        if n<nmax and ts[i]>=last+gap and (not same or sd is None or y[i]==sd): keep[i]=True; last=ts[i]; n+=1; sd=y[i] if sd is None else sd
    return X[keep]
def ev(AA,**k):
    P=pd.concat([buys(A,**k) for A in AA]); n5=len(P)/len(AA); P["hs"]=(P.ret-.91*(P.ret-P.hret))/P.q; P["rr"]=P.ret/P.q; w=P.groupby("market").agg(hs=("hs","sum"),n=("hs","size"),rr=("rr","sum")); d=(P["T"].max()-P["T"].min())/86400+1; m0=w.hs.sum()/w.n.sum(); t=m0/(np.sqrt(((w.hs-w.n*m0)**2).sum())/w.n.sum()); day=50*w.hs.sum()/len(AA)/d; r=P.assign(D=P["T"]//86400).groupby("D").rr.sum()*50/len(AA)
    return f"{n5/d:5.1f}/day {100*m0:+.1f}% (t {t:+.1f}) ${day:5.0f}/day free, raw ${r.mean():+5.0f}/day (sd {r.std():.0f}, worst {r.min():.0f}) per window max {w.n.max()/len(AA):.0f}"
if __name__=="__main__":
    B=dict(l0=7,l1=50,q0=.5,q1=.98,m=.03)
    for nm,k in {"1 buy, 7-50, 3c":dict(gap=0,nmax=1,**B),"1 buy, 4-50, 3c":dict(gap=0,nmax=1,**{**B,"l0":4}),"every 10 min, up to 5":dict(gap=600,nmax=5,**{**B,"l0":4}),"every 5 min, up to 5":dict(gap=300,nmax=5,**{**B,"l0":4}),"every 5 min, up to 10":dict(gap=300,nmax=10,**{**B,"l0":4}),"every 2 min, up to 5":dict(gap=120,nmax=5,**{**B,"l0":4}),"every 2 min, up to 20":dict(gap=120,nmax=20,**{**B,"l0":4}),"every 5 min, up to 5, same side":dict(gap=300,nmax=5,same=True,**{**B,"l0":4}),"every 5 min, up to 5, 2c":dict(gap=300,nmax=5,**{**B,"l0":4,"m":.02}),"every 5 min, up to 5, 5c":dict(gap=300,nmax=5,**{**B,"l0":4,"m":.05}),"+ underdogs .15+ at 5c":dict(gap=300,nmax=5,um=.05,**{**B,"l0":4,"q0":.15}),"4-56 min, every 5, up to 5":dict(gap=300,nmax=5,**{**B,"l0":4,"l1":56})}.items(): print(f"{nm:34s} OLD",ev(OLD,**k),"| NEW",ev(NEW,**k))

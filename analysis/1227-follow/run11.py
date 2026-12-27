import sys,time; sys.path.insert(0,"/home/user/lead")
from run10 import *
K=lambda d,s=None:(d.ev.to_numpy("int64")*1000+d.mk.to_numpy("int64"))*2+(d.side.to_numpy("int64") if s is None else s)
def signals(A0):
    A0=A0.copy(); A0["skill"]=(A0.tp.clip(-2,4).fillna(0)+A0.to.clip(-2,4).fillna(0)+A0.tf.clip(-2,4).fillna(0))/3; A0=A0[(A0.ON>=5)&(A0.skill>.5)].sort_values("ts"); return A0
def build(Sg,T,wait=300,bins=(.5,1.25,2,9)):
    """for every trade on a side that had a skilled buyer on either side before: numbers of skilled wallets and their prices on both sides"""
    t0=time.time(); sg=Sg.assign(k=K(Sg),l=lg(Sg.c.clip(.02,.98))); cols=[]
    for i in range(len(bins)-1): m=(sg.skill>bins[i])&(sg.skill<=bins[i+1]); sg[f"n{i}"]=m*1.; sg[f"l{i}"]=m*sg.l; cols+=[f"n{i}",f"l{i}"]
    sg=sg.sort_values(["k","ts"]); sg[cols]=sg.groupby("k")[cols].cumsum(); sg["at"]=sg.ts+wait; sg=sg.sort_values("at")
    mk=np.unique(sg.k//2); O=T[KEY+["ts","c","fee","w","won","usd"]]; O=O[np.isin(K(O)//2,mk)&O.c.between(.03,.95)&O.won.notna()].copy(); O["k"]=K(O); O["o"]=O.k^1; O["at"]=O.ts.astype("float64"); O=O.sort_values("at")
    own=Sg.assign(k=K(Sg)).groupby(["k","w"]).ts.min().rename("own"); O=O.join(own,on=["k","w"]); O=O[~(O.own<=O.ts)].drop(columns="own")
    x=pd.merge_asof(O,sg[["at","k"]+cols].rename(columns={c:"s"+c for c in cols}),on="at",by="k"); x=pd.merge_asof(x,sg[["at","k"]+cols].rename(columns={"k":"o",**{c:"o"+c for c in cols}}),on="at",by="o"); f=[a+c for a in "so" for c in cols]; x[f]=x[f].fillna(0.); x=x[(x[[c for c in f if c[1]=="n"]].sum(axis=1)>0)]
    print(len(sg),"signals",len(x),"offers",round(time.time()-t0),"s"); return x
def feats2(x,nb=3):
    L=lg(x.c.clip(.02,.98)); X={"one":np.ones(len(x)),"lp":L,"side":x.side*1.}
    for i in range(nb):
        for a,s in (("s",1),("o",-1)):
            n=x[f"{a}n{i}"]; X[f"{a}n{i}"]=np.log1p(n); d=(s*x[f"{a}l{i}"]-n*L)/n.clip(lower=1); X[f"{a}d{i}"]=np.where(n>0,d.clip(-1.5,1.5),0)
    return pd.DataFrame(X,index=x.index)
def thin(x,hours=12):
    """one offer a side per HOURS, for learning"""
    return x.assign(h=(x.ts//(3600*hours))).drop_duplicates(["k","h"])
def rule(x,edge,stake=20.,most=200.):
    r=x[x.edge>=edge].sort_values("ts").drop_duplicates("k").copy(); r["stake"]=np.minimum(stake,most*r.c); r["pn"]=r.stake*(r.won-r.c-r.fee)/r.c; return r
def tellr(name,r):
    if len(r)<20: print(name,len(r)); return
    q=r.groupby("ev").pn.sum(); w=r.groupby(r.ts//(7*DAY)).pn.sum(); d=(r.ts.max()-r.ts.min())/DAY; own=r.ev.map(done); print(f"  {name:22s} {len(r):6d} buys {len(q):5d} q at {r.c.mean():.2f}, expected {100*r.edge.mean():4.1f}c got {100*(r.won-r.c-r.fee).mean():+4.1f}c, {100*r.pn.sum()/r.stake.sum():+5.1f}% ${r.pn.sum():+7.0f} (${r.pn.sum()/d:+5.1f} a day), t {q.mean()/q.std()*len(q)**.5:+.1f} by question {w.mean()/w.std()*len(w)**.5:+.1f} by week, weeks up {(w>0).sum()}/{len(w)}, held {((own-r.ts)/DAY).median():.1f} d")
if __name__=="__main__":
    A0=pd.read_pickle("/home/user/spec/A.pkl"); Sg=signals(A0); x=build(Sg,T); x.to_pickle("/home/user/spec/x.pkl"); cut=1789732800.; print("cut",pd.to_datetime(cut,unit="s"))
    E,L=x[(x.ts<cut)&(x.ev.map(done)<cut)],x[x.ts>=cut]
    for name,tr,te in (("learned early, tested late",E,L),("learned late, tested early",L,x[x.ts<cut])):
        h=thin(tr); X=feats2(h); w=1/np.sqrt(h.groupby("ev").k.transform("size").to_numpy()); b=pd.Series(fit(X,h.won.to_numpy(float),lg(h.c.clip(.02,.98)).to_numpy(),w,50.),X.columns); print("==",name,len(h),b.round(3).to_dict())
        te=te.copy(); te["edge"]=1/(1+np.exp(-(lg(te.c.clip(.02,.98)).to_numpy()+feats2(te).to_numpy()@b.to_numpy())))-te.c-te.fee
        for ed in (.0,.01,.02,.03,.04,.05,.07,.1): tellr(f"edge from {100*ed:.0f}c",rule(te,ed))

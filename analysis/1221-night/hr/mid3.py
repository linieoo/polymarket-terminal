"""Mid-window value buys on hourly/4h windows: does the price last? Buy only what a taker still paid d seconds after the signal, with the edge recomputed then."""
import sys; sys.path.insert(0,"/home/user/audit/hr"); from mid2 import *
def late(T,m,l0,l1,d,q0=.5,q1=.98,within=300,z0=0.):
    X=T[(T.edge>=m)&(T.left>=l0*60)&(T.left<=l1*60)&(T.z>=z0)&(T.q>=q0)&(T.q<=q1)].sort_values(["kind","coin","start","ts"]); out=[]
    for _,g in X.groupby(["kind","coin","start"],sort=False):
        ts=g.ts.values; b=g.buyup.values; k=None
        for i in range(len(g)):      # signal at trade i; the fill is a later trade of the same side that still has the edge
            j=np.nonzero((ts>=ts[i]+d)&(ts<=ts[i]+d+within)&(b==b[i]))[0]
            if len(j): k=j[0]; break
        if k is not None: out.append(g.iloc[k])
    return pd.DataFrame(out)
if __name__=="__main__":
    S={"1h btc":(["1h-btc"],10,45),"1h eth":(["1h-eth"],10,45),"4h btc+eth":(["4h-btc","4h-eth"],20,180)}; al={}
    for nm,(ks,l0,l1) in S.items():
        T=pd.concat([pd.read_pickle(f"M-{k}.pkl") for k in ks]); print("==",nm)
        for m in (.01,.02,.03):
            for d in (0,5,15,30,60): P=late(T,m,l0,l1,d); al.setdefault((m,d),[]).append(P); ln(P,f"edge>={m} still there {d}s later")
        X=T[(T.edge>=.02)&(T.left>=l0*60)&(T.left<=l1*60)&(T.z>=0)&(T.q>=.5)&(T.q<=.98)]; u=X.groupby(["coin","start"]).usd.sum(); print("  dollars at edge>=2c per window with any: median",u.median().round(0),"mean",u.mean().round(0),"windows",len(u)); X=X.assign(s=np.minimum(X["size"],200/X.q)); 
        g=X.groupby(["coin","start"]).apply(lambda v:pd.Series({"p":(v.ret*v.s).sum(),"u":(v.q*v.s).sum()}),include_groups=False); print("  all such trades, at most $200 each: ",round(g.p.sum()),"on",round(g.u.sum()),f"= {100*g.p.sum()/g.u.sum():+.2f}%, t {g.p.mean()/g.p.std()*len(g)**.5:.1f}")
    print("== all together (windows of BTC and ETH, 1h and 4h)")
    for k,v in al.items(): ln(pd.concat(v),f"edge>={k[0]} still there {k[1]}s later")

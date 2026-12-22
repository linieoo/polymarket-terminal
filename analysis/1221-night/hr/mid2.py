import sys; sys.path.insert(0,"/home/user/audit/hr"); import numpy as np, pandas as pd, glob, warnings; warnings.filterwarnings("ignore")
def pk(T,m,l0,l1,z0=0.,z1=99,q0=.5,q1=.98,mu=0.):
    X=T[(T.edge>=m)&(T.left>=l0*60)&(T.left<=l1*60)&(T.z>=z0)&(T.z<z1)&(T.q>=q0)&(T.q<=q1)&(T.usd>=mu)]; return X.sort_values(["kind","coin","start","ts"]).groupby(["kind","coin","start"]).first().reset_index()
def ln(P,nm):
    if len(P)<8: print(f"{nm:46s} {len(P)}"); return
    r=P.ret/P.q; e=P.edge/P.q; d=(P.end.max()-P.end.min())/86400; h=P.end<P.end.median(); wk=((P.end-1793491200)//(7*86400)); dd=r.groupby(pd.to_datetime(P.end,unit="s").dt.date).sum()
    print(f"{nm:46s} {len(P):4d} buys ({len(P)/d:4.1f}/day) price {P.q.mean():.3f} fair {P.pc.mean():.3f} won {P.won.mean():.3f} | real {100*r.mean():+.2f}% (t {r.mean()/r.std()*len(r)**.5:+.1f}), expected {100*e.mean():+.2f}% | halves {100*r[h].mean():+.1f}/{100*r[~h].mean():+.1f} | weeks",(100*r.groupby(wk).mean()).round(0).astype(int).tolist())
if __name__=="__main__":
    for nm,ks in (("1h btc",["1h-btc"]),("1h eth",["1h-eth"]),("4h btc+eth",["4h-btc","4h-eth"])):
        T=pd.concat([pd.read_pickle(f"M-{k}.pkl") for k in ks]); print("==",nm); L=((4,10),(10,20),(20,45),(10,45)) if nm[0]=="1" else ((4,20),(20,60),(60,180),(20,180))
        for l0,l1 in L:
            for m in (0.,.02,.04): ln(pk(T,m,l0,l1),f"{l0}-{l1} min left, favourite, edge>={m}")
            ln(pk(T,-1,l0,l1,1.,3.,.7),f"{l0}-{l1} min left, z 1-3 any price .7-.98"); ln(pk(T,.0,l0,l1,1.,3.,.7),f"{l0}-{l1} min left, z 1-3 edge>=0 .7-.98"); ln(pk(T,.02,l0,l1,1.,3.,.7),f"{l0}-{l1} min left, z 1-3 edge>=.02 .7-.98")

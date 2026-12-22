"""Rules for one buy per window before the last minutes, judged with Bitcoin's direction taken out."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore"); from mid5 import row
def one(T,m,l0,l1,q0,q1,d=0,z0=0.,mx=.1):
    X=T[(T.edge>=m)&(T.edge<mx)&(T.m>=l0)&(T.m<=l1)&(T.q>=q0)&(T.q<=q1)&(T.z>=z0)].sort_values(["wid","ts"]); 
    if d==0: return X.drop_duplicates("wid")
    o=[]
    for _,g in X.groupby("wid",sort=False):
        ts=g.ts.values; b=g.buyup.values
        for i in range(len(g)):
            j=np.nonzero((ts>=ts[i]+d)&(ts<=ts[i]+d+300)&(b==b[i]))[0]
            if len(j): o.append(g.index[j[0]]); break
    return X.loc[o]
def ln(P,nm):
    if len(P)<20: return print(nm,len(P))
    r=P.ret/P.q; h=P.hret/P.q; d=(P.end.max()-P.end.min())/86400; a=P.end<P.end.median(); c=h.groupby(P.end).sum(); n=P.groupby("end").size(); t=c.sum()/np.sqrt((((c-n*h.mean()))**2).sum()); print(f"{nm:52s} {len(P):5d} ({len(P)/d:4.1f}/day) price {P.q.mean():.3f} | raw {100*r.mean():+.2f}% | direction-free {100*h.mean():+.2f}% (t {t:+.1f}), halves {100*h[a].mean():+.1f}/{100*h[~a].mean():+.1f}")
if __name__=="__main__":
    A=pd.read_pickle("M5.pkl"); A["m"]=A.left/60; pd.set_option("display.width",240)
    F=A[(A.q>=.5)&(A.q<=.98)&(A.edge>=0)&(A.edge<.1)]
    print("favourites 50-98c with edge 0-10c, by minutes left"); 
    for k,b in (("1h",[4,7,10,15,20,30,40,50,60]),("4h",[4,10,20,40,60,90,120,180,240])): x=F[F.kind==k]; print(k); print(x.groupby(pd.cut(x.m,b),observed=True).apply(row,include_groups=False).round(2).to_string())
    G=F[(F.m>=10)&(F.m<=np.where(F.kind=="1h",50,210))]
    print("by price"); print(G.groupby(pd.cut(G.q,[.5,.6,.7,.8,.85,.9,.95,.98]),observed=True).apply(row,include_groups=False).round(2).to_string())
    print("by market"); print(G.groupby(["kind","coin"]).apply(lambda v:row(v.assign(kind=1)),include_groups=False).round(2).to_string())
    wk=((G.end-1793491200)//(7*86400)).rename("week"); print("by week"); print(G.groupby(wk).apply(row,include_groups=False).round(2).to_string())
    for nm,K in (("1h btc",[("1h","btc")]),("1h eth",[("1h","eth")]),("4h btc+eth",[("4h","btc"),("4h","eth")]),("all",[("1h","btc"),("1h","eth"),("4h","btc"),("4h","eth")])):
        T=A[[(k,c) in K for k,c in zip(A.kind,A.coin)]]; print("==",nm)
        for d in (0,5,30):
            for m in (0.,.01,.02,.03):
                for q0,q1 in ((.5,.98),(.7,.98)): ln(one(T,m,10,50 if nm[:2]=="1h" else 210,q0,q1,d),f"edge>={m} price {q0}-{q1}, {d}s later, 10+ min left")

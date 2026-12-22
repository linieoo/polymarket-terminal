"""What the calm, certain traders of the days-ahead markets do: kinds, prices, time left, gap to our price (plain and less the usual), holding, and what it earned"""
import numpy as np, pandas as pd, far9, warnings; warnings.filterwarnings("ignore")
A=pd.read_pickle("far/wallets.pkl"); W={"0x6fd0":"0x6fd089a1556cdda1ad5efef08f997a03c7c0a85b","0x20f3":"0x20f35464cb70c0a0b1c4baa512c119875b1737f8","0x726f":"0x726fd4fd2d3f3a48fcbd54d1cecdd933d207d8e7","0xab15":"0xab155a20ff29debee4128e9dd1ea6ab8541c46e5","0xdb5a":"0xdb5ad26b68d77ae966d29e7180147272ab7a3965"}
L=[]
for (k,c),B in A.groupby(["kind","c"]): B=B.sort_values("ts",kind="stable").reset_index(drop=True); f,ok=far9.fairs(B,dict(W=14400,z=1 if k=="hit" else 0),k); fee=.01*B.q*(1-B.q); B["gap"]=np.where(ok,f-B.q-fee,np.nan); B["lev"]=B.f-B.q-fee; L.append(B)
A=pd.concat(L); A["hd"]=A["size"]*A.hret; A["pl"]=A["size"]*A.ret; A["H"]=A.left/60
def pc(x,g): return f"{100*x.hd.sum()/x.usd.sum():+5.1f}% on ${x.usd.sum()/1e3:4.0f}k"
for n,w in W.items():
    X=A[A.wallet==w]; print(f"\n== {n}: {len(X)} trades, ${X.usd.sum():,.0f}, plain {X.pl.sum():+,.0f}, without direction {X.hd.sum():+,.0f}; buys of Yes/No {100*(X.yes&(X.side=='BUY')).mean():.0f}/{100*(~X.yes&(X.side=='BUY')).mean():.0f}%, sells {100*(X.side!='BUY').mean():.0f}%; gap to our plain price {100*X.lev.median():+.1f}c, to the corrected one {100*X.gap.median():+.1f}c (all takers {100*A.lev.median():+.1f} / {100*A.gap.median():+.1f})")
    print("   kinds:"," | ".join(f"{k} {pc(g,0)}" for k,g in X.groupby("kind"))," || coins:"," | ".join(f"{k} {pc(g,0)}" for k,g in X.groupby("c")))
    print("   price:"," | ".join(f"{a:.2f}-{b:.2f} {pc(g,0)}" for a,b in ((.05,.2),(.2,.4),(.4,.6),(.6,.8),(.8,.95)) for g in [X[(X.q>=a)&(X.q<b)]] if len(g)>20))
    print("   hours left:"," | ".join(f"{a}-{b} {pc(g,0)}" for a,b in ((0,12),(12,24),(24,48),(48,72),(72,3000)) for g in [X[(X.H>=a)&(X.H<b)]] if len(g)>20))
    print("   corrected gap:"," | ".join(f"{a}..{b}c {pc(g,0)}" for a,b in ((-20,-2),(-2,0),(0,1),(1,2),(2,4),(4,30)) for g in [X[(100*X.gap>=a)&(100*X.gap<b)]] if len(g)>20))
    print("   plain gap:"," | ".join(f"{a}..{b}c {pc(g,0)}" for a,b in ((-30,-5),(-5,-2),(-2,0),(0,2),(2,5),(5,30)) for g in [X[(100*X.lev>=a)&(100*X.lev<b)]] if len(g)>20))
    X=X.sort_values("ts"); g=X.groupby(["market"]); print("   per market: trades",round(g.size().median(),1),"| dollars",round(g.usd.sum().median(),1),"| sides both in",f"{100*(g.yes.nunique()>1).mean():.0f}%","| seconds between their trades, median",X.ts.diff().median(),"| hours of the day (UTC) busiest",(X.ts//3600%24).value_counts().head(4).index.astype(int).tolist())

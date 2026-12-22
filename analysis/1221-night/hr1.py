import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/work"]; import numpy as np, pandas as pd, slowlib as s, fair01 as f
M=s.markets(); out=[]
for k,L in (("hourly",3600),("4h",14400),("daily",86400)):
    T=s.trades(k,"btc"); T=T.join(M[["T","win"]],on="market")
    for m,g in T.groupby("market"):
        E=int(g["T"].iloc[0]); st=E-L
        if st not in f.O5.k.index: continue
        K=f.O5.k[st]; K=float(K if np.isscalar(K) else K.iloc[0]); 
        o=f.fair(st,t_from=E-900,t_to=E-2,length=L,K=K)
        if o is None: continue
        tg,p,z,sd,lead=o; g=g[(g.ts>=E-880)&(g.ts<E-3)]; 
        if len(g)==0: out.append(dict(kind=k,market=m,E=E,win=g["win"].iloc[0] if len(g) else np.nan)); continue
        i=np.clip(np.searchsorted(tg,(g.ts.values-1.5)*1000)-1,0,len(tg)-1); up=((g.outcome=="Up")==(g.side=="BUY")).values; q=np.where(g.side=="BUY",g.price,1-g.price); zz=np.where(up,z[i],-z[i]); pf=np.where(up,p[i],1-p[i])
        out+= [dict(kind=k,market=m,E=E,win=w,left=E-t,q=a,z=b,p=c,size=d,up=u,won=(w if u else 1-w)) for t,a,b,c,d,u,w in zip(g.ts,q,zz,pf,g["size"],up,g["win"])]
R=pd.DataFrame(out); R.to_pickle("/home/user/audit/slow/H.pkl"); R=R.dropna(subset=["q"]); R["ret"]=R.won-R.q-.01*R.q*(1-R.q); R["usd"]=R.q*R["size"]
print(R.groupby("kind").agg(markets=("market","nunique"),trades=("q","size"),usd=("usd","sum")))
# does the model call the winner? final sign
for k,x in R.groupby("kind"):
    a=x.sort_values("left").groupby("market").first(); print(k,"last trade: side bought with z>0 won",a[a.z>0].won.mean(),len(a[a.z>0]))
b=R[(R.left>=10)&(R.left<=240)]
for lab,x in (("hourly",b[b.kind=="hourly"]),("4h",b[b.kind=="4h"]),("all",b)):
    print(lab); print(x.groupby([pd.cut(x.z,[-50,-2,-1,0,1,1.5,2,3,5,100])],observed=True).apply(lambda v:pd.Series({"trades":len(v),"markets":v.market.nunique(),"usd":v.usd.sum(),"q":np.average(v.q,weights=v["size"]),"won":np.average(v.won,weights=v["size"]),"mk won":v.groupby("market").won.mean().mean(),"ret c":100*np.average(v.ret,weights=v["size"])}),include_groups=False).round(3).to_string())
    y=x[(x.z>=1.5)&(x.q>=.85)&(x.q<=.985)]; g=y.sort_values("left",ascending=False).groupby("market").first(); print("  z>=1.5 at .85-.985: ",len(g),"markets, won",g.won.mean().round(3),"price",g.q.mean().round(3),"ret %",100*(g.ret/g.q).mean().round(4),"usd per market",y.groupby("market").usd.sum().median())

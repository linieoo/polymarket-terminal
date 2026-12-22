"""One hourly-market wallet under the loupe: when, at what price, how far ahead (z), and what it earned."""
import sys; sys.path.insert(0,"/home/user/audit/hr"); import numpy as np, pandas as pd, hr2
T=pd.read_pickle("W.pkl"); c=hr2.c; M=hr2.markets().dropna(subset=["k","final"]); K=M.assign(K=M.k.astype(float)).drop_duplicates(["kind","coin","start"]).set_index(["kind","coin","start"]).K
def look(w,show=True):
    X=T[T.wallet==w].copy(); X["K"]=[K.get((k,co,s),np.nan) for k,co,s in zip(X.kind,X.coin,X.start)]; z=np.full(len(X),np.nan); i=np.arange(len(X)); X=X.reset_index(drop=True)
    for (k,s),ix in X[X.coin=="btc"].groupby(["kind","start"]).indices.items():
        ix=X.index[X.coin=="btc"][ix]; r=X.loc[ix[0]]; e=int(r.start+r.step)
        if e-c.S0>=c.n-5: continue
        L=np.maximum(X.left.values[ix].astype(int)+1,3); z[ix]=hr2.zfor(e,r.K,L)[0]
    X["z"]=np.where(X.bup,z,-z); return X
def tab(X,by,name):
    g=X.groupby(by,observed=True).apply(lambda v:pd.Series({"trades":len(v),"windows":v.start.nunique(),"usd":v.usd.sum(),"q":np.average(v.q,weights=v["size"]),"won":np.average(v.won,weights=v["size"]),"pnl":v.pnl.sum(),"%":100*v.pnl.sum()/v.usd.sum()}),include_groups=False).round(3); print(name); print(g.to_string())
if __name__=="__main__":
    for w in sys.argv[1:]:
        X=look(w); print("=====",w,len(X),"trades",X.start.nunique(),"windows, days",pd.to_datetime(X.ts,unit="s").dt.date.nunique(),"usd",round(X.usd.sum()),"pnl",round(X.pnl.sum()),"side buys",round((X.side=="BUY").mean(),3),"size p50/p90",X.usd.quantile(.5).round(1),X.usd.quantile(.9).round(1))
        tab(X,["kind","coin"],"by market"); tab(X,pd.cut(X.left/60,[0,1,4,10,20,30,45,60,120,240,1440]),"minutes left"); tab(X,pd.cut(X.q,[0,.1,.3,.5,.7,.8,.9,.95,.98,1]),"price"); tab(X[X.z.notna()],pd.cut(X.z,[-50,-1,0,.5,1,1.5,2,3,100]),"z")
        b=X.groupby(["start","kind","coin"]).agg(sides=("bup","nunique"),n=("bup","size"),usd=("usd","sum"),pnl=("pnl","sum")); print("both sides in",(b.sides==2).mean().round(3),"of windows; trades per window",b.n.median(),"usd",b.usd.median().round(0),"; per window won",(b.pnl>0).mean().round(3),"worst",b.pnl.min().round(0),"best",b.pnl.max().round(0)); d=X.groupby(pd.to_datetime(X.ts,unit="s").dt.date).pnl.sum(); print("days up",(d>0).mean().round(2),"daily",d.round(0).astype(int).tolist())

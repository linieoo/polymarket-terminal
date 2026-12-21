"""Are paper fills on an old quote real? Compare every paper taker buy with what real takers paid on the same side at the same time."""
import sys; sys.path.insert(0,"/home/user/audit/work")
import numpy as np, pandas as pd
pd.set_option("display.width",250); pd.set_option("display.max_columns",40)
O=pd.read_pickle("/tmp/O.pkl"); F=pd.read_pickle("/tmp/F.pkl")
F=F[(F.liquidity=="taker")&(F.side=="BUY")].copy()
for k in ("ts","price","shares"): F[k]=F[k].astype(float)
F["ntl"]=F.price*F.shares
f=F.groupby(["bot","run","order_id"]).agg(fts=("ts","min"),sh=("shares","sum"),ntl=("ntl","sum")).reset_index(); f["px"]=f.ntl/f.sh
o=O[(O.order_id!="")&O.window.str.contains("btc-updown-5m")&(O.outcome!="")][["bot","run","order_id","window","outcome","book_age_ms","ask","limit","ts","send_ts","action"]].drop_duplicates(["bot","run","order_id"])
m=f.merge(o,on=["bot","run","order_id"]); m["age"]=pd.to_numeric(m.book_age_ms,errors="coerce"); m["start"]=m.window.str.rsplit("-",n=1).str[1].astype(int); m["u"]=(m.outcome=="Up").astype(int); m["ask"]=pd.to_numeric(m.ask,errors="coerce")
print("taker buys",len(f),"joined",len(m), m.bot.value_counts().head(12).to_dict())
T=pd.read_pickle("/home/user/audit/work/T.pkl"); T["up_buy"]=np.where((T.outcome=="Up")==(T.side.str.upper().str[0]=="B"),1,0)
x=T[(T.ser=="5m")][["start","ts","up_buy","pb"]]; gx={k:(v.ts.values-.75,v.pb.values) for k,v in x.sort_values("ts").groupby(["start","up_buy"])}
r=[]
for q in m.itertuples():
    g=gx.get((q.start,q.u))
    if g is None: r.append((np.nan,)*3); continue
    t=q.fts/1000; a=g[1][(g[0]>=t-.6)&(g[0]<=t+.6)]; b=g[1][(g[0]>t+.6)&(g[0]<=t+2)]; c=g[1][(g[0]>=t-3)&(g[0]<t-.6)]
    r.append(tuple(np.mean(v) if len(v) else np.nan for v in (c,a,b)))
m[["before","now","after"]]=r
m["bin"]=pd.cut(m.age,[-1,50,150,300,600,1000,2000,10**7])
m.to_pickle("/tmp/stale_m.pkl")
for nm,y in (("all bots",m),("one row per window+second",m.assign(sec=m.fts//1000).drop_duplicates(["start","u","sec"]))):
    print(nm); d=y.groupby("bin").agg(n=("px","size"),asked=("ask","mean"),paid=("px","mean"),n_now=("now","count"),real_now=("now",lambda v:(v-y.px[v.index]).mean()),real_after=("after",lambda v:(v-y.px[v.index]).mean()),real_before=("before",lambda v:(v-y.px[v.index]).mean())); print((d.round(4)).to_string())

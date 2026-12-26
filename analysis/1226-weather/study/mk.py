from base import *
import glob
E=events(); T=[]
for f in sorted(glob.glob(RAW+"wx-trades-*.csv.zst")):
    T.append(pd.read_csv(io.BytesIO(Z(f.split("/")[-1])), dtype=dict(ev="int32",mk="int8",yes="int8",buy="int8",price="float32",size="float32",ts="int64",wallet="str")))
T=pd.concat(T,ignore_index=True); print(len(T),"trades"); 
ei={e["i"]:e for e in E}
meta=pd.DataFrame([dict(ev=e["i"],city=e["city"],kind=e["kind"][:4],unit=e["unit"],date=e["date"],w=-1 if e["w"] is None else e["w"],st=CITY.get(e["city"])) for e in E])
a=[];b=[]
for s,d in zip(meta.st,meta.date):
    x=local_day(s if isinstance(s,str) and s in TZ else "ZGSZ",d); a.append(x[0]); b.append(x[1])
meta["t0"]=a; meta["t1"]=b; meta.to_pickle("meta.pkl")
T=T[(T.mk>=0)&(T.price>0)&(T.price<1)]; T=T.merge(meta[["ev","kind","unit","date","w","t0","t1","city"]],on="ev"); T=T[T.w>=0]
T["bet"]=(T.yes==T.buy).astype("int8")          # 1: the taker bets on yes
T["c"]=np.where(T.buy==1,T.price,1-T.price).astype("float32")   # what the bet costs a share
T["won"]=((T.mk==T.w)==(T.bet==1)).astype("int8"); T["h"]=((T.ts-T.t0)/3600).astype("float32")   # hours since local midnight of the day
T["city"]=T.city.astype("category"); T["kind"]=T.kind.astype("category"); T["unit"]=T.unit.astype("category"); T["wallet"]=T.wallet.astype("category")
T.to_pickle("trades.pkl"); print(len(T), T.date.min(), T.date.max(), "wallets", T.wallet.nunique(), "$ a day", round((T.c*T["size"]).sum()/T.date.nunique()))
print(T.memory_usage(deep=False).sum()/1e6,"MB")

import glob, numpy as np, pandas as pd
from pxlib import zread, D
off=pd.read_pickle("off.pkl"); W=pd.Series(np.where(off.final>=off.k,"Up","Down"),index=off.index).where(off.final.notna()&off.k.notna()).dropna()
L=pd.read_pickle("L.pkl"); os_=[]
for p in sorted(glob.glob(f"{D}/audit2/orders-*.csv.zst")):
    o=zread(p,usecols=["bot","window","outcome","order_id"],low_memory=False).dropna(subset=["order_id"]); o["run"]=p[-24:-8]; os_.append(o)
O=pd.concat(os_).drop_duplicates(["run","bot","order_id"]); L=L.merge(O,on=["run","bot","order_id"],how="inner"); L["win"]=L.window.map(W); L=L.dropna(subset=["win"])
s=np.where(L.side=="BUY",1,-1); L["pnl"]=s*((L.outcome==L.win).astype(float)-L.price)*L.shares-L.fee.fillna(0); L["cost"]=L.price*L.shares*(s>0)
L["day"]=pd.to_datetime(L.ts,unit="ms").dt.strftime("%d"); L.to_pickle("Lall.pkl")
t=L.pivot_table(index="bot",columns="day",values="pnl",aggfunc="sum").round(0); t["all"]=L.groupby("bot").pnl.sum().round(0); t["cost"]=L.groupby("bot").cost.sum().round(0); t["roi%"]=(100*t["all"]/t.cost).round(2)
w=L.groupby(["bot","window"]).pnl.sum().groupby("bot"); t["win"]=w.size(); t["t"]=(w.mean()/w.std()*np.sqrt(w.size())).round(1); pd.set_option("display.width",250)
print(t.sort_values("all",ascending=False).to_string())

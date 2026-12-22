"""The calm trader's buys against the slow fair price: does it buy when our fair price says cheap, and does it know more?"""
import numpy as np, pandas as pd, sys, warnings; warnings.filterwarnings("ignore")
A=pd.concat([pd.read_pickle(f"M-{k}.pkl") for k in ("1h-btc","1h-eth","4h-btc","4h-eth","1d-btc","1d-eth")]); A["wid"]=A.kind+A.coin+A.start.astype(str); w=A[A.wallet.str.startswith("0x20f35464cb")]; print(len(w),"trades",w.usd.sum().round(0),"usd; side split",w.side.value_counts().to_dict(),"favourites",(w.q>.5).mean().round(3))
def row(v): 
    s=v["size"]; b=v.groupby("wid").apply(lambda g:pd.Series({"r":(g.ret*g["size"]).sum(),"u":g.usd.sum()}),include_groups=False); return pd.Series({"trades":len(v),"win":len(b),"usd":round(v.usd.sum()),"price":np.average(v.q,weights=s),"fair":np.average(v.pc,weights=s),"won":np.average(v.won,weights=s),"edge c":100*np.average(v.edge,weights=s),"ret %":100*(v.ret*s).sum()/v.usd.sum(),"t":b.r.mean()/b.r.std()*len(b)**.5 if len(b)>2 else np.nan})
pd.set_option("display.width",220)
print(w.groupby(["kind","coin"]).apply(row,include_groups=False).round(3).to_string())
print(w.groupby(["kind",pd.cut(w.left/60,[0,4,10,20,30,45,60,120,240,1440])],observed=True).apply(row,include_groups=False).round(3).to_string())
print(w.groupby(pd.cut(w.edge,[-1,-.05,-.03,-.01,0,.01,.02,.03,.05,.1,1]),observed=True).apply(row,include_groups=False).round(3).to_string())
print(w.groupby(pd.cut(w.z,[-9,0,.5,1,1.5,2,2.5,3,9]),observed=True).apply(row,include_groups=False).round(3).to_string())
o=A[(A.left>=600)&(A.kind.isin(["1h","4h"]))&~A.wallet.str.startswith("0x20f35464cb")&(A.z>.5)&(A.z<3)]; print("everybody else, z .5-3, 10+ min left"); print(o.groupby(pd.cut(o.edge,[-1,-.05,-.03,-.01,0,.01,.02,.03,.05,.1,1]),observed=True).apply(row,include_groups=False).round(3).to_string())
# time between the trader's first buy in a window and what the price did after it

"""Above / between markets on their last day: does the favourite stay cheap against fair value until noon? Direction-free results by time left."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore"); pd.set_option("display.width",220)
def tab(kind,coin):
    T=pd.read_pickle(f"J-{kind}-{coin}.pkl"); T["day"]=T["T"]; f=T[(T.q>=.5)&(T.q<=.98)&(T.left<=2880)&(T.left>=2)]
    def row(v):
        w=v.q*v.sz; b=v.assign(h=v.hret*v.sz).groupby("day").h.sum(); u=w.sum(); return pd.Series({"trades":len(v),"days":v.day.nunique(),"$k":(v.q*v["size"]).sum()/1e3,"price":np.average(v.q,weights=w),"fair":np.average(v.f,weights=w),"won":np.average(v.won,weights=w),"raw %":100*(v.ret*v.sz).sum()/u,"direction-free %":100*(v.hret*v.sz).sum()/u,"t by day":b.mean()/b.std()*len(b)**.5})
    B=[2,15,60,180,360,720,1440,2880]
    for nm,g in (("any edge",f),("edge>=1c",f[(f.edge>=.01)&(f.edge<.1)]),("edge>=2c",f[(f.edge>=.02)&(f.edge<.1)])): print(kind,coin,nm); print(g.groupby(pd.cut(g.left,B),observed=True).apply(row,include_groups=False).round(2).to_string())
for k in ("above","between"):
    for c in ("btc","eth"): tab(k,c)

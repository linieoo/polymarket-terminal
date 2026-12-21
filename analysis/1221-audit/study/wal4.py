import numpy as np, pandas as pd, json
T=pd.read_pickle("T.pkl"); b=1797670800
T["per"]=np.where(T.start<b,"P1","P2")
d=T[(T.pb>=.80)].copy()
d["pbin"]=pd.cut(d.pb,[.8,.85,.9,.95,.97,.98,.99,.995,.9999],right=True,include_lowest=True)
d["lb"]=pd.cut(d.left,[-60,0,20,60,120,180,300,900])
def agg(x):
    ww=x.groupby("slug").pnl.sum()
    return pd.Series(dict(cost=round(x.cost.sum()/1e3),net=round(x.pnl.sum()),roi=round(x.pnl.sum()/x.cost.sum()*100,2),t=round(ww.mean()/ww.std()*np.sqrt(len(ww)),1) if len(ww)>3 else np.nan))
pd.set_option("display.width",250)
for s in ("5m","15m"):
    x=d[d.ser==s]
    r=x.groupby(["pbin","lb","per"],observed=True).apply(agg,include_groups=False).unstack("per")
    print(s); print(r.to_string())

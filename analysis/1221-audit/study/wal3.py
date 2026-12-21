import numpy as np, pandas as pd, json
T=pd.read_pickle("T.pkl"); ids={v:k for k,v in json.load(open("/home/user/audit/d/audit2/wallet-ids.json")).items()}
F=pd.read_pickle("F5.pkl")[["start","ts","secs_left","zv","v3","pv","K","lead","cl","mid","sdv","m2","up"]]
F["sec"]=(F.ts//1000).astype(int)
F=F.drop_duplicates(["start","sec"])
W=[2173,1981,959,2180,994,1431,1143,2243,1520,989,960,1917,2807,2334,622,701,4770,2761]
pd.set_option("display.width",250)
for w in W:
    d=T[(T.wallet==w)].copy()
    d["sec"]=np.floor(d.ts).astype(int)-2
    d=d.merge(F[["start","sec","zv","pv","mid"]],on=["start","sec"],how="left")
    # direction: bought outcome
    buy=d.side.str.upper().str[0]=="B"
    up=(d.outcome=="Up")==buy
    d["zd"]=np.where(up,d.zv,-d.zv)
    q=d.left.quantile([.1,.5,.9]).round(0).tolist(); p=d.pb.quantile([.1,.5,.9]).round(3).tolist()
    ww=d.groupby("slug").pnl.sum()
    print(ids[w][:10],"trades",len(d),"windows",len(ww),"lost",int((ww<0).sum()),"cost",round(d.cost.sum()),"pnl",round(d.pnl.sum(),1),"| 5m %",round((d.ser=="5m").mean(),2),"| left p10/50/90",q,"| price",p,"| buys",round(buy.mean(),2),"| size med",round(d["size"].median(),1),"| z p10/50/90",d.zd.quantile([.1,.5,.9]).round(2).tolist())

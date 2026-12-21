import numpy as np, pandas as pd, json
T=pd.read_pickle("T.pkl"); ids={v:k for k,v in json.load(open("/home/user/audit/d/audit2/wallet-ids.json")).items()}
b=1797670800
F=pd.read_pickle("F5.pkl")[["start","ts","secs_left","zv","pv","K","lead","cl","mid","sdv","m2","s60","s300","a1p","b1p"]]
F["sec"]=(F.ts//1000).astype(int); F=F.drop_duplicates(["start","sec"])
pd.set_option("display.width",250)
for w in (701,622,959,2173,2334,960):
    d=T[(T.wallet==w)&(T.ser=="5m")].copy(); d["sec"]=np.floor(d.ts).astype(int)-2
    d=d.merge(F,on=["start","sec"],how="left")
    buy=d.side.str.upper().str[0]=="B"; up=((d.outcome=="Up")==buy)
    d["zd"]=np.where(up,d.zv,-d.zv); d["pd"]=np.where(up,d.pv,1-d.pv); d["md"]=np.where(up,d.mid,1-d.mid)
    d["dist"]=np.where(up,d.lead-d.K,d.K-d.lead); d["e"]=d.pd-d.pb-.05*d.pb*(1-d.pb)
    d["slip"]=d.pb-d.md
    d["per"]=np.where(d.start<b,1,2)
    print("\n",ids[w][:10],"n",len(d),"roi",round(d.pnl.sum()/d.cost.sum()*100,2),"flat-size roi",round((d.pnl/d.cost).mean()*100,2), "by period flat", (d.pnl/d.cost).groupby(d.per).mean().mul(100).round(2).to_dict(), "price-mid med",round(d.slip.median(),4), "$ dist q",d.dist.quantile([.1,.5,.9]).round(0).tolist())
    d["r"]=d.pnl/d.cost
    d["eb"]=pd.cut(d.e,[-1,-.05,-.02,0,.02,.05,1]); print(d.groupby("eb",observed=True).agg(n=("r","size"),r=("r","mean"),win=("wb","mean"),p=("pb","mean")).round(3).to_string())
    d["lb"]=pd.cut(d.left,[-60,30,60,90,120,150,180,240,300]); print(d.groupby("lb",observed=True).agg(n=("r","size"),r=("r","mean"),win=("wb","mean"),p=("pb","mean")).round(3).T.to_string())

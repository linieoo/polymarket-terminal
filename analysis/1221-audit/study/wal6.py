import numpy as np, pandas as pd, json, sys
T=pd.read_pickle("T.pkl"); ids={v:k for k,v in json.load(open("/home/user/audit/d/audit2/wallet-ids.json")).items()}
F=pd.read_pickle("F5.pkl"); F["sec"]=(F.ts//1000).astype(int); F=F.drop_duplicates(["start","sec"])
w=int(sys.argv[1]); lo,hi=float(sys.argv[2]),float(sys.argv[3]); lmax=int(sys.argv[4])
d=T[(T.wallet==w)&(T.ser=="5m")].copy(); 
first=d.sort_values("ts").groupby("start").first()
print("active from",pd.to_datetime(d.ts.min(),unit="s"),"to",pd.to_datetime(d.ts.max(),unit="s"), "windows", len(first))
print("left hist", np.histogram(first.left,bins=[0,10,20,30,40,45,50,55,58,59,60,61,62,70,90,120,180,300]))
print("price counts", first.price.round(3).value_counts().head(12).to_dict()); print("shares", first["size"].round(1).value_counts().head(8).to_dict(), "usd", (first.cost).round(0).value_counts().head(8).to_dict())
# path of the ask/mid of the bought side around the trade
P=F.set_index(["start","sec"])
rows=[]
for s,r in first.iterrows():
    up=(r.outcome=="Up")
    for k in range(-20,6):
        key=(s,int(np.floor(r.ts))+k)
        if key in P.index:
            q=P.loc[key]; rows.append((s,k,(q.a1p if up else 1-q.b1p),(q.mid if up else 1-q.mid),(q.lead-q.K)*(1 if up else -1),(q.zv if up else -q.zv),r.price))
R=pd.DataFrame(rows,columns=["s","k","ask","mid","dist","z","price"])
print(R.groupby("k")[["ask","mid","dist","z","price"]].mean().round(3).T.to_string())
R.to_pickle(f"w{w}.pkl")

"""What an early exit (corrected z of our side under a threshold) would have done to the real paper buys."""
import numpy as np, pandas as pd, sys, json
src=open("stop2.py").read().split("res={}")[0]; exec(src)
ZS=(-9,-1,-.5,0,.5)
E={zs:exits(st,z,b1,a1,left,up,zs) for zs in ZS}
key={k:i for i,k in enumerate(zip(F.start.values,F.sec.values))}
L=pd.read_pickle("L.pkl")
import glob
from pxlib import zread,D
os_=[]
for p in sorted(glob.glob(f"{D}/audit2/orders-*.csv.zst")):
    o=zread(p,usecols=["bot","window","outcome","order_id"],low_memory=False).dropna(subset=["order_id"]); o["run"]=p[-24:-8]; os_.append(o)
O=pd.concat(os_).drop_duplicates(["run","bot","order_id"])
L=L.merge(O,on=["run","bot","order_id"],how="inner")
L=L[L.window.str.contains("-5m-")&(L.side=="BUY")].copy(); L["slug"]=L.window; L["side_"]=np.where(L.outcome=="Up",0,1)
L["start"]=L.slug.str.rsplit("-",n=1).str[1].astype(int); L["sec"]=(L.ts//1000).astype(int)
ix=[next((key[(s,c+k)] for k in (0,1,2,-1) if (s,c+k) in key),-1) for s,c in zip(L.start,L.sec)]
L["ix"]=ix; print("fills",len(L),"matched",(L.ix>=0).sum()); L=L[L.ix>=0]
sd=L.side_.values
for zs in ZS: L[f"v{zs}"]=np.where(sd==0,E[zs][L.ix.values,0],E[zs][L.ix.values,1])
b=1797670800; L["per"]=np.where(L.start<b,"P1","P2")
rows=[]
for bot,d in L.groupby("bot"):
    if len(d)<60: continue
    r={"bot":bot,"buys":len(d),"cost":round((d.price*d.shares).sum())}
    for per in ("P1","P2"):
        x=d[d.per==per]
        for zs in ZS: r[f"{per} {zs}"]=round(((x[f"v{zs}"]-x.price)*x.shares-x.fee).sum())
    for zs in (-9,-.5,0): 
        w=((d[f"v{zs}"]-d.price)*d.shares-d.fee).groupby(d.start).sum(); r[f"sdw {zs}"]=round(w.std(),1)
    rows.append(r)
pd.set_option("display.width",250); print(pd.DataFrame(rows).to_string(index=False))
L.to_pickle("L5.pkl")

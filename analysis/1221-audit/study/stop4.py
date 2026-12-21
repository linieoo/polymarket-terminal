"""What an early exit (corrected z of our side under a threshold) would have done to the real paper buys of the running bots."""
import glob, numpy as np, pandas as pd, sys, json
from pxlib import zread, D
src=open("stop2.py").read().split("res={}")[0]; exec(src)
E={}
for zs in (-9,-1,-.5,0,.5): E[zs]=exits(st,z,b1,a1,left,up,zs)
key=dict(zip(zip(F.start.values,F.sec.values),range(len(F))))
xs=[]
for p in sorted(glob.glob(f"{D}/audit2/fills-*.csv.zst")):
    try: d=zread(p); d["run"]=p[-24:-8]; xs.append(d)
    except Exception as e: print("skip",p,e)
L=pd.concat(xs,ignore_index=True); print(L.columns.tolist()); print(L.head(2).T)
L.to_pickle("L.pkl")

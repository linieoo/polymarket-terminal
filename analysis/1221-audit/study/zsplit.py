# at which z and price does the safe rule earn? first moment per window in each z band, fresh books only
import numpy as np, pandas as pd
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); F["lagx"]=F.ts-F.exch_ts
f=F[(F.lagx<=300)&F.agree&F.secs_left.between(10,240)&(F.askd>=.80)&(F.askd<=.999)].sort_values("ts")
rows=[]
for z0,z1 in ((1.25,1.5),(1.5,1.75),(1.75,2),(2,2.5),(2.5,3),(3,4),(4,99)):
    for lo,hi in ((.80,.90),(.90,.95),(.95,.97),(.97,.98),(.98,.99),(.99,.9999)):
        x=f[(f.z>=z0)&(f.z<z1)&(f.askd>lo-1e-9 if lo==.80 else f.askd>lo+1e-9)&(f.askd<=hi+1e-9)].drop_duplicates("start")
        if len(x)<5: continue
        r=x.won/x.askd-1-.05*(1-x.askd); rows.append((f"{z0}-{z1}",f"{lo}-{hi}",len(x),int((x.won==0).sum()),100*r.mean(),100*(1-x.askd.mean())))
d=pd.DataFrame(rows,columns=["z","ask","n","lost","ret%","break-even loss%"]); d["loss%"]=(100*d.lost/d.n).round(2)
print(d.round(2).to_string(index=False))

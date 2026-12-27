"""do the bots see what the study saw?  production views against gv_ga / gv_go at the same event and time"""
import json, gzip, glob, sys, numpy as np, pandas as pd
from gbook import *
rows=[]
for f in sorted(glob.glob(ARG[1]+"/views-*.jsonl.gz")):
    for l in gzip.open(f,"rt"):
        r=json.loads(l)
        for slug,h,said,tops in r["views"]:
            if len(said)==3 and said[1] and said[2]: rows.append((slug,r["ts"],h,said[1][0],said[1][1],said[2][0],said[0][0] if said[0] else np.nan))
V=pd.DataFrame(rows,columns="slug ts h m sd old mix".split()); ev={e["slug"]:i for i,e in enumerate(E)} if "slug" in E[0] else None; print(len(V),"views",list(E[0])[:12])
if ev:
    V["ev"]=V.slug.map(ev); A=pd.read_pickle("gb_ga.pkl")[0]; B=pd.read_pickle("gb_go.pkl")[0]; k=lambda e,t:e*10**7+(t-1797000000)//900; V=V[V.ev.notna()]; V["k"]=k(V.ev.astype("int64"),V.ts); 
    for nm,D,c in (("newest",A,"m"),("older",B,"old")):
        D=D.assign(k=k(D.ev.astype("int64"),D.tau.astype("int64"))).drop_duplicates("k").set_index("k"); x=V[V.k.isin(D.index)]; d=D.loc[x.k.values]; mu=(d.mu+d.sh).values; sd=(d.sd*d.fa).values; e=x[c].values-mu; print(nm,len(x),"matched; mean diff",round(float(np.nanmean(e)),3),"mean abs diff",round(float(np.nanmean(np.abs(e))),3),"| 90% under",round(float(np.nanquantile(np.abs(e),.9)),3),"| sd ratio",round(float(np.nanmedian(x.sd.values/sd)),3), "by kind",{kk:round(float(np.nanmean(np.abs(e[(d.kind==kk).values]))),3) for kk in ("high","lowe")},"by hours",{f"{a}..{b}":round(float(np.nanmean(np.abs(e[(x.h>=a).values&(x.h<b).values]))),3) for a,b in ((-36,-24),(-24,0),(0,8),(8,13),(13,23))})

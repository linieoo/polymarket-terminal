import sys,io,glob,os,re; sys.path.insert(0,"/home/user/audit/slow"); from slowlib import zread; import pandas as pd,numpy as np
D="/home/user/audit/d/traders/"
def kind(s):
    s=str(s)
    for k in ("updown-5m","updown-15m","updown-1h","updown-4h","updown-1d"):
        if k in s: return k
    if "up-or-down" in s: return "updown-hr/day"
    if "-above-" in s: return "above"
    if "price-of" in s or "price-on" in s: return "between"
    if "reach" in s or "dip-to" in s or "hit" in s.split("-"): return "hit"
    if "temperature" in s: return "weather"
    return "other"
for p in sorted(glob.glob(D+"activity-*.csv.zst")):
    d=pd.read_csv(io.StringIO(zread(p)))
    if len(d)<1: print(os.path.basename(p),"empty"); continue
    if p.endswith("0x50f7.csv.zst"): print(d.head(2).to_string())
    c=[x for x in d.columns if "slug" in x.lower() or x=="market"][0]; t=[x for x in d.columns if x.lower() in("ts","timestamp")][0]; d["k"]=d[c].map(kind); d["t"]=pd.to_numeric(d[t]); pr=pd.to_numeric(d.price,errors="coerce"); sz=pd.to_numeric(d["size"],errors="coerce"); d["usd"]=pr*sz; d["pr"]=pr
    ty=d.type if "type" in d else pd.Series("TRADE",index=d.index); print("\n==",os.path.basename(p),len(d),"rows",pd.to_datetime(d.t.min(),unit="s"),"->",pd.to_datetime(d.t.max(),unit="s"),"types",ty.value_counts().to_dict())
    q=d[ty=="TRADE"]; g=q.groupby(["k","side"]).agg(n=("usd","size"),usd=("usd","sum"),px=("pr","mean"),p10=("pr",lambda v:v.quantile(.1)),p90=("pr",lambda v:v.quantile(.9)),med=("usd","median"),mk=(c,"nunique")).round(3).sort_values("usd",ascending=False).head(8); print(g.to_string())

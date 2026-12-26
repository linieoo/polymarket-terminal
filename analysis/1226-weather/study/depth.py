from base import *
import gzip
d=json.loads(gzip.open(RAW+"wx-depth-1.json.gz").read()); print("picture taken",time.strftime("%F %T",time.gmtime(d["ts"] if d["ts"]<1e11 else d["ts"]/1000))); rows=[]
for slug,e in d["events"].items():
    if "december" not in slug: continue
    for m in e["markets"]:
        for side in ("yes","no"):
            b=m.get(side) or {}; a=b.get("asks") or []; bi=b.get("bids") or []
            if not a: continue
            p=a[0][0]; rows.append((slug.split("-")[0],slug,m["name"],side,p,bi[0][0] if bi else 0,sum(x*s for x,s in a if x<=p+.0001),sum(x*s for x,s in a if x<=p+.03),sum(x*s for x,s in bi if x>=(bi[0][0] if bi else 0)-.03)))
D=pd.DataFrame(rows,columns="kind ev name side ask bid top3 usd3 bid3".split()); D["b"]=pd.cut(D.ask,[0,.05,.1,.25,.5,.75,.9,.97]); D["day"]=D.ev.str.extract(r"-(\d+)-2026")[0]
print(D.groupby(["kind","b"],observed=True).agg(n=("ask","size"),spread=("ask",lambda x:0),best_usd=("top3","median"),within3c=("usd3","median"),q25=("usd3",lambda x:x.quantile(.25)),q75=("usd3",lambda x:x.quantile(.75)),bids3=("bid3","median")).round(0).to_string())
D["sp"]=D.ask-D.bid; print(D[(D.ask>.1)&(D.ask<.9)].groupby(["kind","day"]).agg(n=("ask","size"),spread=("sp","median"),usd3=("usd3","median")).round(2).to_string())

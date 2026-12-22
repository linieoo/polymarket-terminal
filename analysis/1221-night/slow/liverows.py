"""Live rows of polysim-slow: gaps, fills, later rows, missed. Usage: liverows.py [FROM_HHMM]"""
import gzip,json,sys,collections,datetime as D
frm=sys.argv[1] if len(sys.argv)>1 else "0411"
t0=D.datetime(2026,12,22,int(frm[:2]),int(frm[2:]),tzinfo=D.timezone.utc).timestamp()
rows=[]
with gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt") as f:
    for l in f:
        try: r=json.loads(l)
        except Exception: continue
        t=r.get("ts",0); t=t/1000 if t>1e11 else t
        if t>=t0: r["_t"]=t; rows.append(r)
c=collections.Counter(r["type"] for r in rows); print(c, "from",frm,"to",D.datetime.fromtimestamp(rows[-1]["_t"],D.timezone.utc).strftime("%H:%M:%S") if rows else None)
def hm(t): return D.datetime.fromtimestamp(t,D.timezone.utc).strftime("%H:%M:%S")
for r in rows:
    if r["type"] in("fill","settlement","missed","later"):
        print(hm(r["_t"]),r["type"],{k:v for k,v in r.items() if k not in("ts","type","_t","trade_id")} if r["type"]!="fill" else (r.get("bot_id"),r.get("slug"),r.get("outcome"),r.get("side"),r.get("price"),r.get("shares"),r.get("edge")))
g=[r for r in rows if r["type"]=="gap"]
print("gaps",len(g))
for r in g[-60:]: print(hm(r["_t"]),r["slug"][:52],"Y" if r["yes"] else "N","ask",r["ask"],"fair",round(r["fair"],3),"left_h",round(r["left_h"],2),"usd",round(r["usd"]),"edge",round(r["edge"],3),"top",round(r["edge_top"],3),"usd_top",round(r["usd_top"]),"looks",r["looks"],"lasted",r["lasted"])

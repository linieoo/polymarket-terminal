"""Fills of the bots with resting orders since a UTC time, what each buy was worth later (tape), and the state of their books. restlive.py HHMM"""
import gzip,json,sys,datetime as dt,collections
R=[json.loads(l) for l in gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt")]; t0=dt.datetime(2026,12,22,int(sys.argv[1][:2]),int(sys.argv[1][2:]),tzinfo=dt.timezone.utc).timestamp()*1000; B=("v12","v12b","v12s","v12w","v13","v14","v14b","v15","v15b")
F=[r for r in R if r.get("type")=="fill" and r["bot_id"] in B and r["ts"]>=t0]; L={r["trade_id"]:r for r in R if r.get("type")=="later"}
for b in B:
    f=[r for r in F if r["bot_id"]==b]
    if not f: continue
    c=collections.Counter((r["liquidity"],r["source"],r["side"]) for r in f); o=[r for r in R if r.get("type")=="open_value" and r["bot_id"]==b][-1]; w=[(L[r["trade_id"]]["fair"][-1]-L[r["trade_id"]]["paid"]) for r in f if r["trade_id"] in L and L[r["trade_id"]]["fair"]]; print(b,"worth",round(o["cash"]+o["value"],1),"at fair",round(o["cash"]+o["fair"],1),"open cost",o["cost"],"changes",o.get("order_changes"),dict((" ".join(k),v) for k,v in c.items()),"| worth 30 s later minus paid",round(100*sum(w)/len(w),1) if w else None,"c")
if len(sys.argv)>2:
    for r in F:
        if r["bot_id"] in sys.argv[2].split(","): print(dt.datetime.fromtimestamp(r["ts"]/1000,dt.timezone.utc).strftime("%H:%M:%S"),r["bot_id"],r["slug"].replace("-on-december-22-2026","")[:40],r["side"],"Y" if r["asset"]==r["market_info"]["yes"] else "N",r["price_u"]/1e6,round(r["size_u"]/1e6,1),r["liquidity"][:5],r["source"],"fair",r["fair"],"left",r["left_h"])
print("last row",dt.datetime.fromtimestamp(R[-1]["ts"]/1000,dt.timezone.utc).strftime("%H:%M:%S"))

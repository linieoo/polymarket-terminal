"""One line a bot of the slow and far services: since when, buys, dollars, balance (cash + what the open shares would fetch) from $1,000"""
import gzip,json,collections,time,sys
D="/home/user/audit/d/live/"; NY=lambda ms:time.strftime("%-I:%M %p",time.gmtime(ms/1000-5*3600))
for f in ("live-slow.jsonl.gz","live-far.jsonl.gz"):
    last={}; buys=collections.Counter(); usd=collections.Counter(); sold=collections.Counter(); start={}; lt=0
    for l in gzip.open(D+f,"rt"):
        r=json.loads(l); b=r.get("bot_id"); lt=max(lt,r.get("ts",0))
        if r["type"]=="open_value": last[b]=r; start.setdefault(b,r["ts"])
        if r["type"]=="fill":
            if r["side"]=="BUY": buys[b]+=1; usd[b]+=r["price_u"]*r["size_u"]/1e12
            else: sold[b]+=1
    print(f,"to",NY(lt),"New York")
    for b in sorted(last,key=lambda b:(b[0],int("".join(c for c in b[1:] if c.isdigit()) or 0),b)): r=last[b]; print(f"  {b:5s} since {NY(start[b]):>9s} | {buys[b]:4d} buys ${usd[b]:7,.0f}, {sold[b]:4d} sales | balance {r['cash']+r['value']:7.1f} (at our fair price {r['cash']+r['fair']:7.1f}), open {r['cost']:6.0f}")

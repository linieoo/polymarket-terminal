"""P&L of the slow bots from their own rows. livepl.py [HHMM]: closed trades by bot and kind of market since then, and the 'later' rows"""
import gzip,json,sys,collections,re,datetime as D, numpy as np, pandas as pd
rows=[]
with gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt") as f:
    for l in f:
        try: rows.append(json.loads(l))
        except Exception: pass
frm=sys.argv[1] if len(sys.argv)>1 else "0411"; t0=D.datetime(2026,12,22,int(frm[:2]),int(frm[2:]),tzinfo=D.timezone.utc).timestamp()*1000
def kind(s):
    m=re.match(r"(btc|eth|sol|xrp)-updown-(\w+)-",s)
    return (m[1],m[2]) if m else (re.search("bitcoin|ethereum|solana|xrp",s)[0][:3],"strikes" if s.endswith("-et") else "noon")

hm=lambda t:D.datetime.fromtimestamp(t/1000,D.timezone.utc).strftime("%H:%M"); print("last row",hm(rows[-1]["ts"]))
E={}
for r in rows:
    if r["type"]=="open_value": E.setdefault(r["bot_id"],[]).append((r["ts"],r["cash"]+r["value"],r["cost"]))
F=collections.defaultdict(lambda:[0,0.,0,0.]); L=collections.defaultdict(list); Q=collections.defaultdict(list)
pos={}
for r in rows:
    if r["type"]=="fill":
        p,n,fe=r["price_u"]/1e6,r["size_u"]/1e6,float(r["fee"]); k=(r["bot_id"],r["asset"]); kd=kind(r["slug"])[1]
        if r["side"]=="BUY": q=pos.setdefault(k,[0.,0.]); q[0]+=n; q[1]+=p*n+fe
        else:
            q=pos.get(k)
            if not q or q[0]<=0: continue
            c=q[1]*min(1,n/q[0]); q[0]-=n; q[1]-=c
            if r["ts"]>=t0: Q[r["bot_id"],kd].append((p*n-fe-c,c))
    elif r["type"]=="settlement":
        kd=kind(r["slug"])[1]; pos.pop((r["bot_id"],r["asset"]),None)
        if r["ts"]>=t0: Q[r["bot_id"],kd].append((float(r["payout"])-float(r["cost"]),float(r["cost"])))
    elif r["type"]=="later" and r["ts"]>=t0 and len(r["fair"])==3:
        kd=kind(r["slug"])[1]; L[r["bot_id"],kd].append([x-r["paid"] for x in r["fair"]])
for b,v in E.items():
    a=[x for x in v if x[0]>=t0] or v; line=" ".join(f"{kd}: {sum(x[0] for x in q):+.1f} on {sum(x[1] for x in q):.0f} ({len(q)})" for (bb,kd),q in sorted(Q.items()) if bb==b)
    if line or b in("v8","v9","v9b","v9s","v10","v10s","v11"): print(f"{b:4s} worth {a[0][1]:.0f} at {hm(a[0][0])} -> {v[-1][1]:.0f} | closed: {line}")
print("our price 1/5/30 s after the buy minus paid, cents, by bot and market")
for (b,kd),v in sorted(L.items()):
    v=np.array(v)*100
    if len(v)>=8: print(f"   {b:4s} {kd:8s} {len(v):3d} buys "+" ".join(f"{x:+.1f}" for x in v.mean(0)),"| share still 2c+ cheap after 5 s",f"{(v[:,1]>=2).mean():.0%}")

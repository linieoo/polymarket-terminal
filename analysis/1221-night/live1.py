import gzip,json,collections,sys
R=[json.loads(l) for l in gzip.open("/home/user/audit/d/live/live-20261221-222506.jsonl.gz","rt")]
B=collections.defaultdict(lambda:dict(buys=0,sells=0,cost=0.,rev=0.,pay=0.,fee=0.,mk=collections.defaultdict(lambda:[0.,0.,0.,0.])))
am={}
for r in R:
    if r["type"]=="fill":
        b=B[r["bot_id"]]; p=r["price_u"]/1e6; s=r["size_u"]/1e6; f=float(r["fee"]); m=b["mk"][r["asset"]]
        if r["side"]=="BUY": b["buys"]+=1; b["cost"]+=p*s; m[0]+=p*s+f; m[2]+=s
        else: b["sells"]+=1; b["rev"]+=p*s; m[1]+=p*s-f; m[2]-=s
        b["fee"]+=f
    elif r["type"]=="settlement": B[r["bot_id"]]["mk"][r["asset"]][3]=float(r.get("payout") or 0)*(1 if True else 0); B[r["bot_id"]]["mk"][r["asset"]].append(r.get("winner")); B[r["bot_id"]]["pay"]+=float(r.get("payout") or 0)
s=[r for r in R if r["type"]=="settlement"]; print(s[0]); t=[r["ts"] for r in R]; print((max(t)-min(t))/3.6e6,"h")
for k in sorted(B):
    b=B[k]; done=[m for m in b["mk"].values() if len(m)>4]; w=sum(1 for m in done if m[3]>0 or m[1]>0.6*m[0]); pnl=sum(m[1]+m[3]-m[0] for m in done); lost=[round(m[1]+m[3]-m[0],1) for m in done if m[1]+m[3]-m[0]<-5]; c=sum(m[0] for m in done)
    print(f"{k:7s} buys {b['buys']:3d} sells {b['sells']:3d} tokens settled {len(done):3d} spent ${c:8.0f} P&L {pnl:+8.2f} ({100*pnl/max(c,1):+.2f}%)  losses {lost[:6]}")

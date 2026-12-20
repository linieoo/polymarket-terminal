import json,gzip,glob,csv,collections,time
win={}
for r in csv.DictReader(open("/root/a1220/windows_pnl.csv")): win[r["window"]]=r["winner"]
tok={}; seen=set(); P=collections.defaultdict(lambda:collections.defaultdict(lambda:[0,0.0,0.0,0]))  # wallet->period->[n,cost,pnl,wins]
for f in sorted(glob.glob("/root/polymarket-terminal/data/wallets/live/trades-*.jsonl.gz")):
    try:
        for l in gzip.open(f,"rt"):
            try: r=json.loads(l)
            except ValueError: continue
            if r["src"]=="market":
                d=r["data"]; ids=json.loads(d["clobTokenIds"]); outs=json.loads(d["outcomes"])
                for i,o in zip(ids,outs): tok[i]=(d["slug"],o)
            elif r["src"]=="trades":
                for t in r["data"]:
                    key=(t.get("transactionHash"),t["proxy_wallet"],t["token_id"],t["size"],t["timestamp"])
                    if key in seen: continue
                    seen.add(key)
                    slug=t.get("slug","")
                    if "5m" not in slug or slug not in win: continue
                    o=tok.get(t["token_id"],(None,t.get("outcome")))[1] or t.get("outcome")
                    if not o: continue
                    sz,px=float(t["size"]),float(t["price"]); pay=sz if o==win[slug] else 0
                    sgn=1 if t["side"]=="BUY" else -1
                    per="P1" if t["timestamp"]*1000<1797670800000 else "P2"
                    a=P[t["proxy_wallet"]][per]; a[0]+=1; a[1]+=sgn*sz*px; a[2]+=sgn*(pay-sz*px); a[3]+=(o==win[slug]) if sgn>0 else 0
    except (EOFError,OSError,__import__("zlib").error): pass
print("wallet | P1 (17 Dec-19 Dec 09h): trades, net $ | P2 (19 Dec 09h-20 Dec): trades, net $   (held to settlement; 5m BTC only)")
tot={"P1":[0,0.0],"P2":[0,0.0]}
for w in sorted(P,key=lambda w:-(P[w]["P1"][1]+P[w]["P2"][1]))[:25]:
    a,b=P[w]["P1"],P[w]["P2"]
    for k,v in (("P1",a),("P2",b)): tot[k][0]+=v[0]; tot[k][1]+=v[2]
    print(f"{w[:10]} | {a[0]:5d} {a[2]:+9.0f} (vol ${a[1]:,.0f}) | {b[0]:5d} {b[2]:+9.0f} (vol ${b[1]:,.0f})")
print("wallets tracked:",len(P),"totals top-25:",tot)
both=[w for w in P if P[w]["P1"][0]>20 and P[w]["P2"][0]>20]
print(f"wallets active in both periods: {len(both)}; up in P1: {sum(P[w]['P1'][2]>0 for w in both)}; up in P2: {sum(P[w]['P2'][2]>0 for w in both)}; P1 sum {sum(P[w]['P1'][2] for w in both):+,.0f}; P2 sum {sum(P[w]['P2'][2] for w in both):+,.0f}")

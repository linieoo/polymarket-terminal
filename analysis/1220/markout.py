import json,csv,sys,collections,bisect
B=collections.defaultdict(list)
for r in csv.DictReader(open("/root/a1220/buys.csv")):
    if r["bot"] in ("a1fav","a1","s1","s3"): B[r["window"]].append(r)
F=collections.defaultdict(list)
for l in sys.stdin:
    try: r=json.loads(l)
    except ValueError: continue
    w=r.get("window")
    if w not in B: continue
    ua,ub,da,db=r.get("up_asks"),r.get("up_bids"),r.get("down_asks"),r.get("down_bids")
    if ua and ub and da and db: F[w].append((r["ts"],(ua[0][0]+ub[0][0])/2,(da[0][0]+db[0][0])/2))
P=[("P1 17Dec16h-19Dec09h",0,1797670800000),("P2 19Dec09h-20Dec09h",1797670800000,2e12)]
agg=collections.defaultdict(lambda:collections.defaultdict(list))
for w,bs in B.items():
    f=sorted(F[w]); T=[x[0] for x in f]
    for b in bs:
        ts=int(b["ts"]); i0=bisect.bisect_left(T,ts)
        if i0>=len(f): continue
        k=1 if b["outcome"]=="Up" else 2; ask=float(b["ask"])
        per=next(n for n,a,z in P if a<=ts<z)
        for dt in (0,2,5,15,30,60):
            i=bisect.bisect_left(T,ts+dt*1000)
            if i<len(f) and f[i][0]-ts<dt*1000+3000: agg[(b["bot"],per)][dt].append(f[i][k]-ask)
        agg[(b["bot"],per)]["won"].append(int(b["won"])-ask)
print("markout = mid of the side we bought minus the price we paid, cents (n)")
for k in sorted(agg):
    a=agg[k]; print(k[0],k[1]," ".join(f"+{dt}s {100*sum(a[dt])/len(a[dt]):+.1f}c" for dt in (0,2,5,15,30,60) if a[dt]),f"| final {100*sum(a['won'])/len(a['won']):+.1f}c n {len(a['won'])}")

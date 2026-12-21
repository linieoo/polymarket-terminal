import json,sys,bisect,collections,math,csv
F=collections.defaultdict(list); B=[]; W={}
for l in sys.stdin:
    try: r=json.loads(l)
    except ValueError: continue
    t=r["type"]
    if t=="features": F[r["window"]].append(r)
    elif t=="decision": B.append(r)
    elif t=="window_end" and r["bot_id"]=="a1": W[r["window"]]=r
for v in F.values(): v.sort(key=lambda r:r["ts"])
out=csv.writer(open(sys.argv[1],"w")); out.writerow("bot ts window outcome ask q usd won secs_left s10 s60 s300 dist z spot_lead cl_gap opp_ask own_depth opp_bid imb move30 margin_end lead_flips".split())
def at(fs,ts):
    T=[x["ts"] for x in fs]; i=bisect.bisect_right(T,ts)-1
    return fs[max(i,0)]
for r in B:
    w=r["window"]; fs=F.get(w); e=W.get(w)
    if not fs or not e or not e.get("winner"): continue
    f=at(fs,r["ts"]); up=r["outcome"]=="Up"; k=e.get("k_official") or f.get("k")
    sp=f.get("spot"); sl=f.get("secs_left") or 0
    if not (sp and k): continue
    d=(sp-k) if up else (k-sp)
    s3=f.get("s300"); z=d/(s3*sp*math.sqrt(max(sl,1))) if s3 else None
    # BTC move over the 30 s before the buy, signed for our side
    T=[x["ts"] for x in fs]; j=bisect.bisect_left(T,r["ts"]-30000); p0=fs[j].get("spot")
    mv=((sp-p0) if up else (p0-sp)) if p0 else None
    # how often the leader flipped in the window before the buy
    fl=0; prev=None
    for x in fs[:bisect.bisect_right(T,r["ts"])]:
        if x.get("spot") and x.get("k"):
            s=x["spot"]>x["k"]
            if prev is not None and s!=prev: fl+=1
            prev=s
    ob=f.get("down_asks" if up else "up_asks") or []; obid=f.get("down_bids" if up else "up_bids") or []
    own=f.get("up_asks" if up else "down_asks") or []
    fin=e.get("own_final_twap"); m=((fin-k) if up else (k-fin)) if fin else None
    cl=f.get("cl_twap"); 
    out.writerow([r["bot_id"],r["ts"],w,r["outcome"],r.get("ask"),r.get("q"),r.get("usd"),int(e["winner"]==r["outcome"]),round(sl,1),f.get("s10"),f.get("s60"),s3,round(d,2),z and round(z,2),f.get("spot_lead"),cl and round(((sp-cl) if up else (cl-sp)),2),ob[0][0] if ob else None,round(sum(x[1] for x in own[:3]),1),obid[0][0] if obid else None,f.get("imbalance_up"),mv and round(mv,2),m and round(m,2),fl])

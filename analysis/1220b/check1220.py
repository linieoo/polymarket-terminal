import json,sys,collections,time,bisect,os
OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
H=lambda ts:time.strftime("%H",time.gmtime(ts/1000))
holds=collections.defaultdict(collections.Counter); buys=collections.defaultdict(collections.Counter)
wend=collections.defaultdict(list); rej=collections.Counter(); B=[]; shadow=collections.defaultdict(list)
feat={}; lead={}; winner={}; spot=collections.defaultdict(list); stale=collections.defaultdict(list)
for l in sys.stdin:
    try: r=json.loads(l)
    except ValueError: continue
    t=r["type"]; b=r.get("bot_id","")
    if t=="decision":
        a=r["action"]
        if a=="hold":
            holds[b][r["reason"]]+=1
            if r["reason"]=="stale_book": stale[b].append(r["ts"])
        elif a=="buy": buys[b][H(r["ts"])]+=1; B.append(r)
        elif a=="shadow_buy": shadow[b].append(r)
        else: buys[b][a]+=1
    elif t=="window_end":
        wend[b].append(r)
        if b=="a1": winner[r["window"]]=r["winner"]
    elif t=="order_link" and r.get("status")=="rejected": rej[(b,(r.get("error") or "")[:60])]+=1
    elif t=="features" and b=="a1":
        w=r["window"]; feat.setdefault(w,[]).append((r["ts"],r.get("up_asks"),r.get("up_bids"),r.get("down_asks"),r.get("down_bids"),r.get("s300")))
        if r.get("spot") and r.get("k") and r.get("secs_left") is not None and "5m" in w:
            d=lead.setdefault(w,{})
            for m in (240,120,30):
                if r["secs_left"]<=m and m not in d: d[m]="Up" if r["spot"]>r["k"] else "Down"
        if r.get("spot"): spot[H(r["ts"])].append(r["spot"])
p=print
p("== per bot since 09:17: net | windows traded | win% | worst | buys | top holds")
rows=[]
for b in sorted(set(wend)|set(buys)):
    ws=[w for w in wend[b] if (w.get("cost") or 0)>0]; net=sum(w["pnl"] for w in wend[b])
    rows.append((net,b,len(ws),sum(w["pnl"]>0 for w in ws)/len(ws) if ws else None,min([w["pnl"] for w in ws],default=None),sum(v for k,v in buys[b].items() if k.isdigit()),holds[b].most_common(4)))
for net,b,n,wr,worst,nb,hs in sorted(rows,reverse=True):
    p(f"{b:7s} {net:+7.0f} {n:3d} {('%3.0f%%'%(100*wr)) if wr is not None else '  - '} {worst if worst is None else round(worst)} buys {nb} | {hs}")
p("\n== buys per hour"); hrs=sorted({h for c in buys.values() for h in c if h.isdigit()})
p("bot     "+" ".join(hrs))
for b in sorted(buys): p(f"{b:7s} "+" ".join(f"{buys[b].get(h,0):2d}" for h in hrs))
p("\n== rejects",dict(rej))
p("\n== stale_book holds by hour (a1fav)",collections.Counter(H(x) for x in stale["a1fav"]))
# a1fx mode by ask band
fx=[r for r in B if r["bot_id"]=="a1fx"]
calm=[r for r in fx if r.get("ask",0)>=0.80]; busy=[r for r in fx if r.get("ask",0)<0.80]
def res(v):
    w=[winner.get(r["window"])==r["outcome"] for r in v if r["window"] in winner]
    return f"{len(v)} buys, won {sum(w)}/{len(w)}"
p("\n== a1fx calm-mode buys (ask>=0.80):",res(calm),"| busy-mode buys:",res(busy))
p("   a1fx calm buys by hour",collections.Counter(H(r["ts"]) for r in calm),"busy by hour",collections.Counter(H(r["ts"]) for r in busy))
# a1fcb timeline
ev=sorted([(r["ts"],"real") for r in B if r["bot_id"]=="a1fcb"]+[(r["ts"],"shadow",r.get("cb_mean")) for r in shadow["a1fcb"]])
segs=[];cur=None
for e in ev:
    if cur is None or cur[0]!=e[1]: cur=[e[1],e[0],e[0],0]; segs.append(cur)
    cur[2]=e[0]; cur[3]+=1
p("\n== a1fcb timeline:",[(k,time.strftime('%H:%M',time.gmtime(a/1000)),time.strftime('%H:%M',time.gmtime(z/1000)),n) for k,a,z,n in segs])
sh=[r for r in shadow["a1fcb"] if r["window"] in winner]
p("   shadow buys won",sum(winner[r['window']]==r['outcome'] for r in sh),"/",len(sh),"last cb_mean",shadow["a1fcb"][-1].get("cb_mean") if shadow["a1fcb"] else None)
# a1fdl
p("\n== a1fdl first day_loss_limit hold:", None)
# market context
p("\n== hour | s300 med | BTC range $ | leader won @240/120/30")
lw=collections.defaultdict(lambda:[0,0,0,0])
for w,d in lead.items():
    if w in winner:
        h=H((int(w.rsplit('-',1)[1])+300)*1000); c=lw[h]; c[0]+=1
        for i,m in enumerate((240,120,30)): c[i+1]+=d.get(m)==winner[w]
for h in sorted(spot):
    s3=sorted(x[5] for w in feat for x in feat[w] if x[5] and H(x[0])==h)
    c=lw[h]; p(h, f"{s3[len(s3)//2]:.1e}" if s3 else "-", round(max(spot[h])-min(spot[h])), "/".join(f"{c[i]/c[0]:.0%}" for i in (1,2,3)) if c[0] else "-")
# markout per family
fam=lambda b:"a1" if b.startswith("a1") else b[0]
F={w:sorted(v) for w,v in feat.items()}
mo=collections.defaultdict(lambda:collections.defaultdict(list))
for r in B:
    w=r["window"]; f=F.get(w)
    if not f or w not in winner: continue
    T=[x[0] for x in f]; ts=r["ts"]; ask=r.get("ask")
    if ask is None: continue
    k=(1,2) if r["outcome"]=="Up" else (3,4)
    for dt in (0,60):
        i=bisect.bisect_left(T,ts+dt*1000)
        if i<len(f) and f[i][k[0]] and f[i][k[1]]: mo[fam(r["bot_id"])][dt].append((f[i][k[0]][0][0]+f[i][k[1]][0][0])/2-ask)
    mo[fam(r["bot_id"])]["settle"].append((winner[w]==r["outcome"])-ask)
p("\n== markout (mid of our side minus price paid, cents)")
for k,v in mo.items(): p(k," ".join(f"{dt}: {100*sum(x)/len(x):+.1f}c (n {len(x)})" for dt,x in v.items()))
# bugs: both sides in a window, cap exceeded, ask > max
both=collections.Counter(); spent=collections.defaultdict(float)
sides=collections.defaultdict(set)
for r in B:
    sides[(r["bot_id"],r["window"])].add(r["outcome"]); spent[(r["bot_id"],r["window"])]+=r.get("usd") or 0
p("\n== windows where a bot bought both sides:",collections.Counter(b for (b,w),s in sides.items() if len(s)>1))
p("== windows over $60 of buy decisions (a1 family):",[(b,w[-10:],round(v)) for (b,w),v in spent.items() if b.startswith("a1") and v>60.5][:10])
json.dump({"rows":[(b,net,n,wr,worst,nb) for net,b,n,wr,worst,nb,_ in rows]},open(f"{OUT}/bots.json","w"))

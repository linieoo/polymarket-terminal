import json,sys,collections,time,bisect,csv,os
OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
H=lambda ts:time.strftime("%m-%d %H",time.gmtime(ts/1000))
feat_t=[];feat_s=[]; hour=collections.defaultdict(lambda:{"s300":[],"spot":[],"lag":[]})
rejected=set(); lead={}; winner={}; wend=[]; buys=[]
for line in sys.stdin:
    try: r=json.loads(line)
    except ValueError: continue
    t=r.get("type")
    if t=="features":
        h=H(r["ts"]); hr=hour[h]
        if r.get("exch_ts") and r.get("recv_ts"): hr["lag"].append(r["recv_ts"]-r["exch_ts"])
        if r.get("s300"): hr["s300"].append(r["s300"]); feat_t.append(r["ts"]); feat_s.append(r["s300"])
        if r.get("spot"): hr["spot"].append(r["spot"])
        if r.get("spot") and r.get("k") and r.get("secs_left") is not None:
            d=lead.setdefault(r["window"],{})
            for m in (240,120,30):
                if r["secs_left"]<=m and m not in d: d[m]="Up" if r["spot"]>r["k"] else "Down"
    elif t=="window_end":
        if r["bot_id"]=="a1": winner[r["window"]]=r["winner"]
        if (r.get("cost") or 0)>0: wend.append((r["bot_id"],r["ts"],r["window"],r["pnl"],r["cost"],r["winner"]))
        if r.get("winner"): winner.setdefault(r["window"],r["winner"])
    elif t=="decision" and str(r.get("action","")).startswith("buy"):
        buys.append(r)
    elif t=="order_link" and r.get("status")=="rejected":
        rejected.add(r.get("decision_id"))
order=sorted(range(len(feat_t)),key=lambda i:feat_t[i]); FT=[feat_t[i] for i in order]; FS=[feat_s[i] for i in order]
def s300_at(ts):
    i=bisect.bisect_right(FT,ts)-1
    return FS[i] if i>=0 and ts-FT[i]<5000 else None
def pct(v,q):
    v=sorted(v); return v[min(len(v)-1,int(len(v)*q))] if v else None
fee=lambda p:0.05*p*(1-p)
BK=[(0,3e-5,"<3e-5"),(3e-5,4e-5,"3-4e-5"),(4e-5,5e-5,"4-5e-5"),(5e-5,6.5e-5,"5-6.5e-5"),(6.5e-5,8e-5,"6.5-8e-5"),(8e-5,1e-4,"8e-5-1e-4"),(1e-4,9,">=1e-4")]
def bk(s):
    for a,b,n in BK:
        if s is not None and a<=s<b: return n
    return "none"
# per-buy rows
rows=[]
print('rejected decisions dropped:',len(rejected))
for r in buys:
    if r.get('decision_id') in rejected: continue
    w=r.get("window"); o=r.get("outcome"); ask=r.get("ask") or r.get("price"); 
    if not w or w not in winner or not o or not ask: continue
    s=r.get("s300") or s300_at(r["ts"]); won=winner[w]==o
    usd=r.get("usd") or r.get("amount")
    ret=((1 if won else 0)-ask-fee(ask))/ask
    rows.append(dict(bot=r["bot_id"],ts=r["ts"],hour=H(r["ts"]),window=w,outcome=o,ask=ask,q=r.get("q"),s300=s,bucket=bk(s),won=int(won),usd=usd,ret=ret))
with open(f"{OUT}/buys.csv","w") as f:
    wr=csv.DictWriter(f,fieldnames=list(rows[0])); wr.writeheader(); wr.writerows(rows)
with open(f"{OUT}/windows_pnl.csv","w") as f:
    wr=csv.writer(f); wr.writerow(["bot","ts","window","pnl","cost","winner","s300_end"]); [wr.writerow([*x,s300_at(x[1]-60000)]) for x in wend]
SPLIT=1797714000000
def table(bot,split=None,title=""):
    print(f"\n{bot} {title}: bucket | n | win% | avg ask | avg q | ret/buy | net$ (usd-weighted est.)")
    for _,_,n in BK+[(0,0,"none")]:
        v=[x for x in rows if x["bot"]==bot and x["bucket"]==n and (split is None or (x["ts"]<SPLIT)==split)]
        if not v: continue
        qs=[x["q"] for x in v if x["q"]]
        net=sum((x["usd"] or 0)*x["ret"] for x in v)
        print(f"  {n:10s} {len(v):4d} {sum(x['won'] for x in v)/len(v):5.0%} {sum(x['ask'] for x in v)/len(v):.3f} {sum(qs)/len(qs) if qs else 0:.3f} {sum(x['ret'] for x in v)/len(v):+.3f} {net:+8.0f}")
table("a1fav",None,"ALL"); table("a1fav",True,"before 19 Dec 09:00"); table("a1fav",False,"after 19 Dec 09:00")
for b in ("a1","s1","s3","l1b","a1fs5"): table(b,None,"ALL")
# m1one per window by s300 at end-60s
print("\nper-window by s300 (1 min before end): bot | bucket | windows | net | per window")
for b in ("m1one","m1","a1fav","s1","s3","l1b"):
    for _,_,n in BK:
        v=[x for x in wend if x[0]==b and bk(s300_at(x[1]-60000))==n]
        if v: print(f"  {b:6s} {n:10s} {len(v):4d} {sum(x[3] for x in v):+8.0f} {sum(x[3] for x in v)/len(v):+6.2f}")
# calibration by tercile
v=[x for x in rows if x["bot"]=="a1fav" and x["s300"] and x["q"]]
ss=sorted(x["s300"] for x in v); t1,t2=ss[len(ss)//3],ss[2*len(ss)//3]
print(f"\na1fav calibration by s300 tercile (cuts {t1:.1e}, {t2:.1e}): q band | n | avg q | win%")
for name,lo,hi in (("low",0,t1),("mid",t1,t2),("high",t2,9)):
    for qa,qb in ((0.5,0.6),(0.6,0.7),(0.7,0.8),(0.8,1.01)):
        u=[x for x in v if lo<=x["s300"]<hi and qa<=x["q"]<qb]
        if u: print(f"  {name:4s} {qa:.1f}-{qb:.1f} {len(u):4d} {sum(x['q'] for x in u)/len(u):.3f} {sum(x['won'] for x in u)/len(u):.0%}")
# hourly
print("\nhour | s300 med | range$ | lead won @240/120/30 | a1fav net | a1fav buys won% | avg q | avg ask | lag p90")
wh=collections.defaultdict(list)
for x in wend:
    if x[0]=="a1fav": wh[H(x[1])].append(x[3])
lw=collections.defaultdict(lambda:[0,0,0,0])
for w,d in lead.items():
    if w in winner and "5m" in w:
        # hour of the window end from the slug start + 300
        st=int(w.rsplit("-",1)[1]); h=H((st+300)*1000); c=lw[h]; c[0]+=1
        for i,m in enumerate((240,120,30)): c[i+1]+=d.get(m)==winner[w]
for h in sorted(hour):
    hr=hour[h]; b=[x for x in rows if x["bot"]=="a1fav" and x["hour"]==h]; c=lw[h]
    print(h, f"{pct(hr['s300'],.5):.1e}" if hr["s300"] else "-", round(max(hr["spot"])-min(hr["spot"])) if hr["spot"] else "-",
          "/".join(f"{c[i]/c[0]:.0%}" for i in (1,2,3)) if c[0] else "-", f"{sum(wh[h]):+.0f}", len(b), f"{sum(x['won'] for x in b)/len(b):.0%}" if b else "-",
          f"{sum(x['q'] or 0 for x in b)/len(b):.3f}" if b else "-", f"{sum(x['ask'] for x in b)/len(b):.3f}" if b else "-", pct(hr["lag"],.9))
# per-bot per hour since 09:00 19 Dec
print("\nper-bot net by hour since 19 Dec 09:00 UTC")
pb=collections.defaultdict(lambda:collections.Counter())
for x in wend:
    if x[1]>=SPLIT: pb[x[0]][H(x[1])[-2:]]+=x[3]
hs=sorted({h for c in pb.values() for h in c})
print("bot   "+" ".join(f"{h:>5s}" for h in hs)+"  total")
for b in sorted(pb,key=lambda b:sum(pb[b].values())):
    print(f"{b:6s}"+" ".join(f"{pb[b].get(h,0):+5.0f}" for h in hs)+f" {sum(pb[b].values()):+6.0f}")
# gate open windows since 07:52 19 Dec
g0=1797666720000
ws=collections.defaultdict(float)
for t,s in zip(FT,FS):
    if t>=g0:
        w=t//300000; ws[w]=max(ws[w],s)
print(f"\n5m windows since 07:52: {len(ws)}; any second s300>=8e-5: {sum(v>=8e-5 for v in ws.values())}; >=1e-4: {sum(v>=1e-4 for v in ws.values())}")
for thr in (8e-5,1e-4):
    a=[x for x in rows if x["bot"]=="a1fav" and x["s300"]]
    hi=[x for x in a if x["s300"]>=thr]; lo=[x for x in a if x["s300"]<thr]
    f=lambda v:(len(v),round(sum((x['usd'] or 0)*x['ret'] for x in v)),f"{sum(x['ret'] for x in v)/len(v):+.3f}" if v else "-")
    print(f"a1fav buys s300>={thr:.0e}: n/net/ret {f(hi)}  below: {f(lo)}")

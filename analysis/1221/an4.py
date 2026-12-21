import csv,glob,sys,math
exec(open(sys.argv[2]).read().split("SPLIT=")[0].split("R=[]")[0])
R=[]
for f in sorted(glob.glob(sys.argv[1])): R+=list(csv.DictReader(open(f)))
fl=lambda x:float(x) if x not in ("",None,"None") else None
SPLIT=1797670800000; S=[]
for r in R:
    a=fl(r["ask"])
    if not a or a<0.80 or r["bot"] not in {"s1","s2","s3","l1","l1b","l2","l3","a1fx","a1fxm","a1x"}: continue
    for k in ("secs_left","s300","dist","usd"): r[k]=fl(r[k])
    r["ask"]=a; r["won"]=int(r["won"]); r["ts"]=int(r["ts"]); r["pnl"]=r["usd"]*(r["won"]/a-1)-r["usd"]*0.05*(1-a); S.append(r)
Phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
def q_floor(r,b):  # model win prob with an extra $b of settlement/price-source noise
    if r["dist"] is None or not r["s300"]: return None
    sd=math.sqrt((r["s300"]*46000)**2*max(r["secs_left"],1)+b*b); return Phi(r["dist"]/sd)
def row(name,keep):
    out=[]
    for bot in ("s1","s2","s3","l1b","l3","a1fx","a1x"):
        p=[]
        for per in (0,1):
            v=[r for r in S if r["bot"]==bot and (r["ts"]>=SPLIT)==per]
            if v: p.append(f"{sum(r['pnl'] for r in v if keep(r)):+5.0f}")
            else: p.append("  -")
        out.append(f"{bot} {'/'.join(p)}")
    print(f"{name:32s} "+"  ".join(out))
row("no filter (P1/P2)",lambda r:True)
for d in (10,15,20,25): row(f"dist >= ${d}",lambda r,d=d:r["dist"] is None or r["dist"]>=d)
for b in (10,15,20): row(f"noise ${b}: q-ask-fee >= 0.02",lambda r,b=b:(q_floor(r,b) is None) or q_floor(r,b)-r["ask"]-0.05*r["ask"]*(1-r["ask"])>=0.02)
row("dist>=15 & ask<=0.95",lambda r:(r["dist"] is None or r["dist"]>=15) and r["ask"]<=0.95)

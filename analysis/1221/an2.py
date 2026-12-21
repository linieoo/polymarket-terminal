import csv,glob,sys,math,collections
R=[]
for f in sorted(glob.glob(sys.argv[1])): R+=list(csv.DictReader(open(f)))
fl=lambda x:float(x) if x not in ("",None,"None") else None
SAFE={"s1","s2","s3","l1","l1b","l2","l3","a1fx","a1fxm","a1x"}
S=[]
for r in R:
    a=fl(r["ask"])
    if r["bot"] not in SAFE or not a or a<0.80: continue
    for k in ("ask","secs_left","s10","s300","dist","z","opp_bid","usd"): r[k]=fl(r[k])
    r["won"]=int(r["won"]); r["flips"]=int(r["lead_flips"]); r["ts"]=int(r["ts"])
    r["pnl"]=r["usd"]*((r["won"]/a)-1)-r["usd"]*0.05*(1-a)
    S.append(r)
SPLIT=1797670800000  # 19 Dec 09:00 UTC
Phi=lambda x:0.5*(1+math.erf(x/math.sqrt(2)))
def calib(name,key,edges):
    print(f"\n{name}: n | won% | avg ask | normal-model win% (from z) ")
    for lo,hi in zip(edges,edges[1:]):
        v=[r for r in S if r[key] is not None and lo<=r[key]<hi]
        if not v: continue
        zz=[Phi(r["z"]) for r in v if r["z"] is not None]
        print(f"  {lo}-{hi}: {len(v):5d} | {100*sum(r['won'] for r in v)/len(v):5.1f}% | {sum(r['ask'] for r in v)/len(v):.3f} | {100*sum(zz)/max(len(zz),1):5.1f}%")
calib("by ask","ask",[0.8,0.85,0.9,0.95,0.97,1.0])
calib("by z","z",[-9,0.5,0.75,1.0,1.25,1.5,2.0,2.5,3,99])
calib("by lead flips before the buy","flips",[0,1,2,3,4,6,9,99])
calib("by opposite best bid","opp_bid",[0,0.03,0.06,0.1,0.15,0.2,1])
calib("by $ distance from K","dist",[-99,5,10,15,20,30,50,999])
# autocorrelation: unique windows lost by s1
s1=sorted([r for r in S if r["bot"]=="s1"],key=lambda r:r["ts"]); seq=[]
seenw=set()
for r in s1:
    if r["window"] in seenw: continue
    seenw.add(r["window"]); seq.append(r["won"])
p=1-sum(seq)/len(seq); pairs=sum(1 for a,b in zip(seq,seq[1:]) if not a and not b)
print(f"\ns1 windows {len(seq)}, loss rate {p:.3f}, back-to-back losses {pairs} vs {p*p*(len(seq)-1):.1f} expected by chance")
# filters
def bt(name,keep):
    print(f"\n{name}")
    for bot in ("s1","s2","s3","l1b","l3","a1fx","a1x"):
        out=[]
        for per,cond in (("P1",lambda r:r["ts"]<SPLIT),("P2",lambda r:r["ts"]>=SPLIT)):
            v=[r for r in S if r["bot"]==bot and cond(r)]
            if not v: out.append(f"{per} -"); continue
            k=[r for r in v if keep(r)]; d=[r for r in v if not keep(r)]
            out.append(f"{per} {sum(r['pnl'] for r in v):+6.0f}->{sum(r['pnl'] for r in k):+6.0f} (skips {len(d)}: {sum(1-r['won'] for r in d)} losses)")
        print(f"  {bot:5s} "+" | ".join(out))
bt("F1 z >= 1.2 (robust distance in sds)",lambda r:r["z"] is None or r["z"]>=1.2)
bt("F2 lead flips before buy <= 3",lambda r:r["flips"]<=3)
bt("F3 opposite best bid <= 0.10",lambda r:r["opp_bid"] is None or r["opp_bid"]<=0.10)
bt("F4 ask >= 0.85",lambda r:r["ask"]>=0.85)
bt("F1+F2",lambda r:(r["z"] is None or r["z"]>=1.2) and r["flips"]<=3)
bt("$ distance >= 15",lambda r:r["dist"] is None or r["dist"]>=15)

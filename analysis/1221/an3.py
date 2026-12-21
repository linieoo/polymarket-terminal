import csv,glob,sys,collections
R=[]
for f in sorted(glob.glob(sys.argv[1])): R+=list(csv.DictReader(open(f)))
fl=lambda x:float(x) if x not in ("",None,"None") else None
SPLIT=1797670800000
A=[]
for r in R:
    if r["bot"] not in ("a1","a1fav","a1fm8","a1f1","a1fcb","a1fx","a1fxm","a1x"): continue
    a=fl(r["ask"]); q=fl(r["q"]); u=fl(r["usd"])
    if not a or not u: continue
    r.update(ask=a,q=q,usd=u,won=int(r["won"]),ts=int(r["ts"]),z=fl(r["z"]),dist=fl(r["dist"]),s300=fl(r["s300"]),secs=fl(r["secs_left"]),flips=int(r["lead_flips"]))
    r["pnl"]=u*(r["won"]/a-1)-u*0.05*(1-a); A.append(r)
def tab(name,key,edges,bots=("a1","a1fav")):
    print(f"\n{name}  (P1 | P2: n, win%, avg ask, $ per $100 bet)")
    for lo,hi in zip(edges,edges[1:]):
        line=[]
        for per in (0,1):
            v=[r for r in A if r["bot"] in bots and (r["ts"]>=SPLIT)==per and r[key] is not None and lo<=r[key]<hi]
            line.append(f"{len(v):5d} {100*sum(r['won'] for r in v)/len(v):5.1f}% {sum(r['ask'] for r in v)/len(v):.2f} {100*sum(r['pnl'] for r in v)/sum(r['usd'] for r in v):+6.1f}" if v else "    -")
        print(f"  {lo:>7}-{hi:<7} "+" | ".join(line))
tab("a1+a1fav by ask","ask",[0,0.3,0.5,0.6,0.7,0.8,0.9,1])
tab("a1+a1fav by q-ask (model edge)","edge",[]) if False else None
for r in A: r["edge"]=r["q"]-r["ask"] if r["q"] is not None else None
tab("a1+a1fav by model edge q-ask","edge",[-1,0.03,0.05,0.08,0.12,0.2,1])
tab("a1+a1fav by secs left","secs",[0,60,120,180,240,301])
tab("a1+a1fav by s300","s300",[0,3e-5,5e-5,7e-5,1e-4,1.5e-4,1])
tab("a1+a1fav by $ distance from K","dist",[-999,-15,0,15,30,60,9999])
tab("a1+a1fav by lead flips","flips",[0,1,3,6,99])

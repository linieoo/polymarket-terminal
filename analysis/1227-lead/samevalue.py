"""do both exchanges settle on the same number?  Kalshi's results bound its value; does every Polymarket range agree with some value inside the bounds?"""
import json,gzip,re,math
exec(open("twinall.py").read().split("def over")[0].split("D=float")[0]); 
src=open("twinall.py").read(); exec("def span"+src.split("def span")[1].split("def over")[0])
TICK=dict(gas=.0001,ships=1,shippeak=1,rotten=1,wetmonth=.01)
P=json.load(gzip.open("hist/pairs.json.gz","rt")); tot={}; bad=[]
for x in P:
    g=x["g"]
    if g not in TICK: continue
    t=TICK[g]; yes=[m[4] for m in x["m"] if m[2]=="yes" and m[3]=="greater"]; no=[m[4] for m in x["m"] if m[2]=="no" and m[3]=="greater"]
    if not yes and not no: continue
    lo=max(yes)+t if yes else -math.inf; hi=min(no) if no else math.inf     # Kalshi's value lies in [lo, hi]
    n=tot.setdefault(g,[0,0,0]); n[0]+=1; clash=0
    for a in x["p"]:
        r=json.loads(a["r"]) if isinstance(a["r"],str) else a["r"]; w=float(r[0]) if r else None; e=span(a["l"],t)
        if w not in(0.,1.) or not e: continue
        n[1]+=1; L,H=(-math.inf if e[0] is None else e[0]),(math.inf if e[1] is None else e[1])
        inside=lo>=L-1e-9 and hi<=H+1e-9; outside=hi<L-1e-9 or lo>H+1e-9
        if inside and w==0 or outside and w==1: clash+=1; bad.append((g,x["slug"][:60],a["l"],w,"Kalshi",round(lo,4),round(hi,4)))
    n[2]+=clash>0
print("kind: [events, ranges, events with a clash]",tot)
for b in bad: print(b)

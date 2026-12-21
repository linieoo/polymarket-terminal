import json,sys,collections,statistics as st
W=collections.defaultdict(list); E={}
for l in sys.stdin:
    try: r=json.loads(l)
    except ValueError: continue
    if r["type"]=="window_end": E[r["window"]]=r; continue
    if r.get("spot") and r.get("secs_left") is not None and "5m" in r["window"]: W[r["window"]].append((r["secs_left"],r["spot"],r.get("k")))
mv=collections.defaultdict(list); rev=collections.Counter(); n=0
def at(v,s):
    b=min(v,key=lambda x:abs(x[0]-s)); return b if abs(b[0]-s)<3 else None
for w,v in W.items():
    pts={s:at(v,s) for s in (240,180,120,60,1)}
    if any(p is None for p in pts.values()): continue
    for a,b in ((240,180),(180,120),(120,60),(60,1)): mv[f"{a}->{b}"].append(abs(pts[b][1]-pts[a][1]))
    e=E.get(w); k=e and e.get("k_official")
    if k:
        n+=1
        for s in (120,60):
            lead=pts[s][1]>k
            if lead!=(e["winner"]=="Up"): rev[s]+=1
        # leader at 60s with >= $15 margin that lost
        if abs(pts[60][1]-k)>=15 and (pts[60][1]>k)!=(e["winner"]=="Up"): rev["60s_15usd"]+=1
print("windows",len(mv["60->1"]))
for k,v in mv.items(): print(f"|BTC move| {k}s: median ${st.median(v):.1f}  p90 ${sorted(v)[int(len(v)*.9)]:.1f}  p99 ${sorted(v)[int(len(v)*.99)]:.1f}")
print("settled",n,"leader at 120s lost",rev[120],"at 60s lost",rev[60],"leader by >=$15 at 60s lost",rev["60s_15usd"])

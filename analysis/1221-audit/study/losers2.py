import numpy as np, pandas as pd, time
R=pd.read_pickle("/home/user/audit/work/R.pkl"); F=pd.read_pickle("/home/user/audit/work/F7.pkl")
R=R[(R.len==300)&R.zv.notna()].copy(); R["lose"]=((R.zv>0)!=R.up)
for a,b in ((20,120),(10,240),(5,240)):
    q=R[R.left.between(a,b)&(R.zv.abs()>=2)].sort_values(["start","left"],ascending=[True,False])
    f=q.drop_duplicates("start"); L=f[f.lose]; print(f"z>=2 first time in {a}-{b}s: windows {len(f)}, lost {len(L)} = {100*len(L)/len(f):.2f}%",{p:f"{int(f[f.per==p].lose.sum())}/{(f.per==p).sum()}" for p in ("P0","P1","P2")})
    fa=f[f.agree]; print("    with the exchanges agreeing:",len(fa),"lost",int(fa.lose.sum()),f"{100*fa.lose.mean():.2f}%")
L=R[R.left.between(5,240)&(R.zv.abs()>=2)].sort_values(["start","left"],ascending=[True,False]).drop_duplicates("start"); L=L[L.lose]
F["lagx"]=F.ts-F.exch_ts
for r in L.itertuples():
    z=R[R.start==r.start].set_index("left").zv*np.sign(r.zv); s=np.sign(r.zv)
    x=F[F.start==r.start]; side=lambda y: np.where(s>0,y.a1p,1-y.b1p)
    ask=[]; 
    for l in (r.left,r.left-5,r.left-10,r.left-20,r.left-30,r.left-45,r.left-60,r.left-90):
        y=x[(x.secs_left<=l+1)&(x.secs_left>l-3)].head(1); ask.append(f"{l}s z{z.get(l,np.nan):.1f}"+(f" ask {float(side(y)[0]):.2f}" if len(y) else ""))
    print(time.strftime("%d %H:%M",time.gmtime(r.start)),r.start,r.per,"agree" if r.agree else "disagree","| "+" | ".join(a for a in ask if not a.startswith("-")))

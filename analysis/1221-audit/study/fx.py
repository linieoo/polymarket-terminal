import numpy as np, pandas as pd, sys; sys.path.insert(0,"/home/user/audit/work")
import fair01
F=pd.read_pickle("/home/user/audit/work/F7.pkl")
s=1797836100; o=fair01.fair(s); K=fair01.O5.k[s]; print("K",K,"final",fair01.O5.final[s])
tg,p,z,sd,lead=o; left=s+300-tg/1000
for l in np.arange(75,20,-1.5):
    i=np.searchsorted(-left,-l); x=F[(F.start==s)&(F.secs_left<=l+.7)&(F.secs_left>l-.7)].head(1)
    print(f"left {l:5.1f} z {z[i]:+.2f} lead {lead[i]-K:+.1f} sd {sd[i]:.1f}", *( [f"Up bid {x.b1p.iloc[0]} ask {x.a1p.iloc[0]} age {x.ts.iloc[0]-x.exch_ts.iloc[0]}"] if len(x) else []))
i=np.where((left<56)&(left>50))[0]; print("100 ms steps:", " ".join(f"{left[k]:.1f}:{z[k]:+.2f}" for k in i))
# F7-based comparison of exits: threshold and persistence at 1 Hz
f=F[(F.ts-F.exch_ts<=300)&F.agree].sort_values("ts"); m=np.zeros(len(f),bool)
for lo,hi,zz in ((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2)): m|=((f.askd>lo+1e-9)&(f.askd<=hi+1e-9)&(f.z>=zz)).values
G={k:v for k,v in F.sort_values("ts").groupby("start")}
for a,b in ((20,120),(10,240)):
    X=f[m&f.secs_left.between(a,b).values].drop_duplicates("start")
    for ez in (-99,0,-.25,-.5,-.75,-1,-1.5):
        for pers in (0,1,2):
            if ez==-99 and pers: continue
            tot=0; ns=0; bad=0
            for r in X.itertuples():
                g=G[r.start]; g=g[(g.ts>r.ts+300)&(g.secs_left>2)]; zz=np.where(r.su>0,g.zv,-g.zv); c=zz<ez; val=float(r.won)
                run=0
                for j in range(len(g)):
                    run=run+1 if c[j] else 0
                    if run>pers:
                        # sell at the bid of the next row (about a second later)
                        k=min(j+1,len(g)-1); bid=g.b1p.values[k] if r.su>0 else 1-g.a1p.values[k]
                        if not np.isfinite(bid): bid=0.0
                        val=bid-.05*bid*(1-bid); ns+=1; bad+=r.won==1; break
                tot+=val/r.askd-1-.05*(1-r.askd)
            print(f"{a}-{b}s exit z<{ez} for >{pers} rows: {len(X)}w total {tot:+.2f} = {100*tot/len(X):+.2f}%/buy, exits {ns}, of them winners {bad}")

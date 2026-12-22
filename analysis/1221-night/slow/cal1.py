"""Is the slow fair price right inside hourly and 4-hour windows? Favourite's chance against what happened: two years to 31 Oct, and since 1 Nov."""
import numpy as np, fair, warnings; warnings.filterwarnings("ignore")
for sym in ("BTCUSDT","ETHUSDT"):
    F=fair.Fair(sym); n=len(F.lp)-1; ts=F.ts.astype(np.int64); r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]
    for W,Ls in ((60,((10,15,20),(25,30,40,45))),(240,((20,30,40),(60,80,100,120),(140,160,180)))):
        s=np.nonzero(ts%(W*60)==0)[0]; s=s[(s>43300)&(s+W<n)]; mid=lambda i:(F.lp[i]+F.lp[i-1])/2          # 60 s average ending at the minute, roughly
        for L in Ls:
            rows=[]
            for l in L:
                i=s+W-l; K=np.exp(mid(s)); fin=mid(s+W); p=F.above(F.t0+i*60.,F.t0+(s+W)*60.-40,K); up=fin>=mid(s); f=np.maximum(p,1-p); w=np.where(p>=.5,up,~up).astype(float); rows.append((s,f,w))
            S=np.concatenate([r[0] for r in rows]); f=np.concatenate([r[1] for r in rows]); w=np.concatenate([r[2] for r in rows]); new=S>=F.cut; q=[]
            for a,b in ((.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,.95),(.95,.98)):
                m=(f>=a)&(f<b); g=lambda k:f"{100*(w[m&k].mean()-f[m&k].mean()):+5.1f}"+f" (se {100*w[m&k].std()/max(1,len(np.unique(S[m&k])))**.5:3.1f})"; q.append(f"{a}-{b}: {g(~new)} / {g(new)}")
            print(sym[:3],f"{W//60}h window, {L[0]}-{L[-1]} min left, real minus fair in points, 2 years / since 1 Nov:"," | ".join(q))

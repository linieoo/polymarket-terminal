"""the picture of the lead: after a jump of Kalshi's chance of a range (at least J in 30 minutes), where are both prices by the minute?  leadpath.py KIND PART J"""
import sys; KIND,PART,J=sys.argv[1],sys.argv[2],float(sys.argv[3]); sys.argv=["x",KIND,PART,"KLGA,KORD,KDAL"]
from kalmove import *
t=X.t.values.astype("int64"); ev=X.ev.values; st=np.flatnonzero(np.r_[True,ev[1:]!=ev[:-1]]); en=np.r_[st[1:],len(ev)]; TAU=np.arange(-90,185,5)
Q=q; got=[]
for a,b in zip(st,en):
    T=t[a:b]; idx={x:i for i,x in enumerate(T)}
    last=np.full((11,2),-1e18)
    for i in range(a,b):
        h=X.h.values[i]; j=idx.get(t[i]-1800)
        if j is None or not -11<=h<17: continue
        d=P[i]-P[a+j]
        for k_ in np.flatnonzero(np.abs(d)>=J):
            s=int(d[k_]>0)
            if t[i]-last[k_,s]<4*3600: continue
            last[k_,s]=t[i]; row=[]
            for tau in TAU:
                m=idx.get(t[i]+tau*60); row+= [np.nan,np.nan] if m is None else [P[a+m,k_],Q[a+m,k_]]
            base=P[a+j,k_],Q[a+j,k_]; sg=1 if s else -1
            got.append([X.d.values[i],k_,sg,h]+[sg*(v-base[n%2]) for n,v in enumerate(row)])
G=np.array([g[4:] for g in got],float); print(KIND,PART,"jumps",len(G),"| up",sum(g[2]==1 for g in got),"| days",len({str(g[0]) for g in got}))
ok=np.isfinite(G).all(1); G2=G[ok]; print("with the whole path",ok.sum())
for i,tau in enumerate(TAU):
    if tau%15==0 or -30<=tau<=30: print(f"{tau:+4d} min  Kalshi {100*G2[:,2*i].mean():+5.1f}c   Polymarket {100*G2[:,2*i+1].mean():+5.1f}c")
np.save(f"leadpath_{KIND}_{PART}.npy",np.c_[TAU,G2[:,0::2].mean(0)*100,G2[:,1::2].mean(0)*100])
W=X.w.values.astype(int); res=[]
for a,b in zip(st,en):
    T=t[a:b]; idx={x:i for i,x in enumerate(T)}; last=np.full((11,2),-1e18)
    for i in range(a,b):
        h=X.h.values[i]; j=idx.get(t[i]-1800)
        if j is None or not -11<=h<17: continue
        d=P[i]-P[a+j]
        for k_ in np.flatnonzero(np.abs(d)>=J):
            s=int(d[k_]>0)
            if t[i]-last[k_,s]<4*3600: continue
            last[k_,s]=t[i]; sg=1 if s else -1; res.append((str(X.d.values[i]),h,sg,sg*(float(W[i]==k_)-Q[i,k_]),sg*(P[i,k_]-Q[i,k_]),sg*(P[a+j,k_]-Q[a+j,k_]),Q[i,k_]))
R=pd.DataFrame(res,columns="d h sg gain gap before q".split())
def line(x,nm):
    if len(x)<12: return
    z=x.groupby("d").gain.sum(); se=np.sqrt((z**2).sum())/len(x); print(f"  {nm:26s} {len(x):4d} jumps, gap to Polymarket now {100*x.gap.mean():+5.1f}c (before {100*x.before.mean():+5.1f}c); the result is {100*x.gain.mean():+5.1f}c beyond Polymarket's middle price (t {x.gain.mean()/se:+.1f})")
line(R,"all"); line(R[R.sg==1],"up"); line(R[R.sg==-1],"down")
for h0,h1 in ((-11,-6),(-6,0),(0,5),(5,9),(9,13),(13,17)): line(R[(R.h>=h0)&(R.h<h1)],f"hour {h0} to {h1}")

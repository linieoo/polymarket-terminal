"""The banded safe rule on 15-minute windows: 17-21 Dec telemetry with fresh books, and 90 days of prices"""
import sys; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src"); sys.path.insert(0,"/home/user/audit/scripts")
import numpy as np, pandas as pd, fair01
from polysim.strategy.bots import us_open
X=pd.read_pickle("/tmp/feat_all.pkl"); off=pd.read_pickle("/home/user/audit/work/off.pkl"); K15={int(s.rsplit("-",1)[1]):(k,v) for s,k,v in zip(off.index,off.k,off.final) if "-15m-" in s and k==k and v==v}
A=X[(X.series=="15")&(X.secs_left<=420)].sort_values(["start","ts"]); print("15m windows with books",A.start.nunique()); rows=[]
for s,g in A.groupby("start"):
    if s not in K15: continue
    K,fin=K15[s]; o=fair01.fair(s,t_from=s+480,length=900,K=K)
    if o is None: continue
    tg,p,z,sd,lead=o; i=((g.ts.values-tg[0])//100).astype(int); k=(i>=0)&(i<len(tg)); g=g[k]; i=i[k]; rows.append(pd.DataFrame({"start":s,"ts":g.ts.values,"left":g.secs_left.values,"age":g.ts.values-g.exch_ts.values,"z":z[i],"agree":(lead[i]>K)==(z[i]>0),"a":np.where(z[i]>0,g.a1p.values,1-g.b1p.values),"bid":np.where(z[i]>0,g.b1p.values,1-g.a1p.values),"won":((fin>=K)==(z[i]>0)).astype(float)}))
F=pd.concat(rows); sg=np.sign(F.z); q=F.groupby("start",sort=False).z; F["zl"]=np.where(sg>0,q.rolling(4,min_periods=1).min().reset_index(level=0,drop=True),-q.rolling(4,min_periods=1).max().reset_index(level=0,drop=True))
B99=((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2)); B98=B99[:2]; G1=((.8999,.99,2),)
F["uo"]=[us_open(int(t//1000)//300*300) for t in F.ts]
for nm,B,a,b,col in (("g1 20-120",G1,20,120,"z"),("g2 10-240",G1,10,240,"z"),("g6 10-240",B99,10,240,"z"),("g8 10-240",B98,10,240,"z"),("g7 10-240",B98,10,240,"zl"),("g6 10-400",B99,10,400,"z"),("g8 10-400",B98,10,400,"z"),("g7 10-400",B98,10,400,"zl")):
    zz=F[col].abs() if col=="z" else F.zl; m=np.zeros(len(F),bool)
    for lo,hi,z in B: m|=((F.a>lo+1e-9)&(F.a<=hi+1e-9)&(zz>=z)).values
    Y=F[m&(F.age<=300).values&F.agree.values&F.left.between(a,b).values&~F.uo.values].drop_duplicates("start"); r=Y.won/Y.a-1-.05*(1-Y.a); print(f"{nm}: {len(Y)} of {F.start.nunique()} windows, wrong {int((Y.won==0).sum())}, ask {Y.a.mean():.3f}, {100*r.mean():+.2f}%/buy (held) t {r.mean()/r.std()*len(r)**.5:.1f}")
D=np.load("/home/user/audit/d/b90.npz"); c=np.load("/home/user/audit/d/b90_c.npy"); s0=int(D["s0"]); x=D["x"]; cs=np.concatenate([[0],np.cumsum(x)]); lv=c[0]+c[2]*np.log(D["r5"])+c[3]*np.log(D["r10"])+c[4]*np.log(D["r90"]); v=np.maximum(np.exp(lv),(3e-4)**2/60); n=len(x)
L=np.arange(245,9,-1); tw=lambda e:(cs[e]-cs[e-60])/60
for W,nm in ((300,"5m"),(900,"15m")):
    st=np.arange(6000//W*W+W,n-W-100,W); K=tw(st); fin=tw(st+W); Z=np.empty((len(st),len(L)),np.float32)
    for j,l in enumerate(L):
        i=st+W-l; done=min(max(60-l,0),60); Aa=(cs[i]-cs[i-done])/max(done,1); m=(done*Aa+(60-done)*x[i-1])/60; w=l-40 if l>60 else (60-done)**3/10800; Z[:,j]=(m-K)/(m*np.sqrt(v[i-1]*w+(1.1e-5)**2))
    up=fin>=K; uo=np.array([us_open(int(s0+s+W-300)) for s in st])
    for z0 in (1.5,1.75,2.0):
        s=np.where(Z>=z0,1,np.where(Z<=-z0,-1,0)); h=(s!=0).any(1)&~uo; k=(s!=0).argmax(1); wr=(s[np.arange(len(s)),k]>0)!=up; run=np.zeros(len(s),int); prev=np.zeros(len(s),int); g=np.zeros(Z.shape,bool)
        for j in range(len(L)): run=np.where((s[:,j]!=0)&(s[:,j]==prev),run+1,np.where(s[:,j]!=0,1,0)); prev=s[:,j]; g[:,j]=run>3
        h3=g.any(1)&~uo; k3=g.argmax(1); wr3=(s[np.arange(len(s)),k3]>0)!=up
        print(f"90 days {nm} z>={z0}: first time wrong {100*wr[h].mean():.2f}% of {h.sum()} (at {L[k[h]].mean():.0f} s left), after 3 s {100*wr3[h3].mean():.2f}%")

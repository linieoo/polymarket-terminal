"""How often is the leader wrong after z reaches a level: 90 days, by lasting certainty, by New York time, by volatility"""
import numpy as np, pandas as pd, datetime as dt, sys
from zoneinfo import ZoneInfo
D=np.load("/home/user/audit/d/b90.npz"); s0=int(D["s0"]); x,r5,r10,r90,K,fin,st=(D[k] for k in ("x","r5","r10","r90","K","fin","st")); c=np.load("/home/user/audit/d/b90_c.npy")
cs=np.concatenate([[0],np.cumsum(x)]); lv=c[0]+c[2]*np.log(r5)+c[3]*np.log(r10)+c[4]*np.log(r90); v=np.exp(lv)
L=np.arange(245,9,-1); Z=np.empty((len(st),len(L)),np.float32)
for j,l in enumerate(L):
    i=st+300-l; done=min(max(60-l,0),60); A=(cs[i]-cs[i-done])/max(done,1); S=x[i-1]; m=(done*A+(60-done)*S)/60; w=l-40 if l>60 else (60-done)**3/10800; sd=m*np.sqrt(v[i-1]*w+(1.1e-5)**2); Z[:,j]=(m-K)/sd
up=(fin>=K); t=pd.to_datetime(s0+st,unit="s",utc=True).tz_convert("America/New_York"); wd=np.asarray(t.dayofweek<5); mins=np.asarray(t.hour*60+t.minute); slot=mins//15; day=np.asarray((s0+st)//86400)
def first(z0,h,a,b):
    """index of the first second with z>=z0 on one side for h more seconds; -> bought side right?, window mask"""
    ok=(L>=a)&(L<=b); s=np.where(Z>=z0,1,np.where(Z<=-z0,-1,0)); r=np.zeros_like(s); run=np.zeros(len(s),int); prev=np.zeros(len(s),int)
    good=np.zeros(Z.shape,bool)
    for j in range(len(L)):
        run=np.where((s[:,j]!=0)&(s[:,j]==prev),run+1,np.where(s[:,j]!=0,1,0)); prev=s[:,j]; good[:,j]=(run>h)&ok[j]
    has=good.any(1); k=good.argmax(1); side=s[np.arange(len(s)),k]; return has,(side>0)!=up,k
half=len(st)//2
print("windows",len(st)); res={}
for z0 in (1.5,1.75,2.0,2.5,3.0):
    for h in (0,3,5,10):
        has,wr,k=first(z0,h,10,240); q=has; a=wr[q]; ix=np.nonzero(q)[0]; res[z0,h]=(has,wr,k)
        print(f"z>={z0} held {h:2d} s: bought {q.sum()} wrong {a.sum()} = {100*a.mean():.2f}% | halves {100*wr[q&(np.arange(len(q))<half)].mean():.2f}/{100*wr[q&(np.arange(len(q))>=half)].mean():.2f} | last week {100*wr[q&(day>=day.max()-6)].mean():.2f}")
np.savez("/home/user/audit/d/b90z.npz",Z=Z,L=L,up=up,wd=wd,mins=mins,day=day)
for z0,h in ((1.5,0),(2.0,0),(1.5,3)):
    has,wr,k=res[z0,h]; print(f"z>={z0} held {h}: wrong % by New York hour, weekdays"); g=pd.DataFrame({"h":mins//60,"w":wr,"wd":wd})[has]; y=g[g.wd].groupby("h").w.agg(["mean","size"]); print("  "+" ".join(f"{h}:{100*m:.1f}" for h,(m,_) in zip(y.index,y.values))); y=g[~g.wd].groupby("h").w.mean(); print("  weekend "+" ".join(f"{h}:{100*m:.1f}" for h,m in y.items())+f" | all weekday {100*g[g.wd].w.mean():.2f} weekend {100*g[~g.wd].w.mean():.2f}")
has,wr,k=res[1.5,0]; g=pd.DataFrame({"s":slot,"w":wr})[has&wd]; y=g.groupby("s").w.agg(["mean","size","sum"]); print("weekday quarter hours 7:30-12:00 New York, z>=1.5:"); print("  "+" ".join(f"{int(s)//4}:{int(s)%4*15:02d}={int(q)}/{int(n)}" for s,(m,n,q) in zip(y.index,y.values) if 30<=s<48))
has,wr,k=res[2.0,0]; g=pd.DataFrame({"s":slot,"w":wr})[has&wd]; y=g.groupby("s").w.agg(["mean","size","sum"]); print("z>=2:"); print("  "+" ".join(f"{int(s)//4}:{int(s)%4*15:02d}={int(q)}/{int(n)}" for s,(m,n,q) in zip(y.index,y.values) if 30<=s<48))

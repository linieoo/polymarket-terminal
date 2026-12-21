"""90 days: what do the wrong calls have in common? Features at the first second with |z| >= z0 (10-240 s left)"""
import numpy as np, pandas as pd, sys
D=np.load("/home/user/audit/d/b90.npz"); s0=int(D["s0"]); x,r5,r10,r90,K,fin,st=(D[k] for k in ("x","r5","r10","r90","K","fin","st")); c=np.load("/home/user/audit/d/b90_c.npy"); Zf=np.load("/home/user/audit/d/b90z.npz"); Z,L,up,wd,mins,day=(Zf[k] for k in ("Z","L","up","wd","mins","day"))
n=len(x); lx=np.log(x); d1=np.zeros(n); d1[1:]=(lx[1:]-lx[:-1])**2; c1=np.concatenate([[0],np.cumsum(d1)])
def r(i,w): return np.maximum((c1[i]-c1[i-w])/w,1e-13)
d10=np.zeros(n); d10[10:]=(lx[10:]-lx[:-10])**2/10; c10=np.concatenate([[0],np.cumsum(d10)]); lv=c[0]+c[2]*np.log(r5)+c[3]*np.log(r10)+c[4]*np.log(r90)
def feats(z0,h=0):
    s=np.where(Z>=z0,1,np.where(Z<=-z0,-1,0)); run=np.zeros(len(s),int); prev=np.zeros(len(s),int); good=np.zeros(Z.shape,bool)
    for j in range(len(L)):
        run=np.where((s[:,j]!=0)&(s[:,j]==prev),run+1,np.where(s[:,j]!=0,1,0)); prev=s[:,j]; good[:,j]=(run>h)&(L[j]<=240)
    q=np.nonzero(good.any(1)&(st>90000))[0]; k=good[q].argmax(1); sg=s[q,k]; i=st[q]+300-L[k]; y=(sg>0)!=up[q]; V=np.exp(lv[i-1]); X={}
    X["ln vol 10s/60s"]=np.log(r(i,10)/r(i,60)); X["ln vol 60s/5min"]=np.log(r(i,60)/r(i,300)); X["ln vol 5min/90min"]=np.log(r(i,300)/r(i,5400)); X["ln vol 90min/24h"]=np.log(r(i,5400)/r(i,86400)); X["ln vol level 24h"]=np.log(r(i,86400)); X["ln vol level now"]=lv[i-1]
    for w in (3,10,30,60,120,240): X[f"move {w}s toward leader (sd)"]=sg*(lx[i-1]-lx[i-1-w])/np.sqrt(V*w)
    X["biggest 1s jump in 60s (sd)"]=np.array([np.sqrt(d1[j-60:j].max()) for j in i])/np.sqrt(V); X["seconds left"]=L[k].astype(float); X["distance bp"]=1e4*np.abs(x[i-1]/K[q]-1)
    X["trend 15min (sd)"]=sg*(lx[i-1]-lx[i-901])/np.sqrt(V*900); X["trend 60min (sd)"]=sg*(lx[i-1]-lx[i-3601])/np.sqrt(V*3600); X["efficiency 5min"]=np.abs(lx[i-1]-lx[i-301])/np.maximum(np.array([np.abs(np.diff(lx[j-300:j])).sum() for j in i]),1e-9)
    X["us open 9:30-10"]=(wd[q]&(mins[q]>=570)&(mins[q]<600)).astype(float); X["weekend"]=(~wd[q]).astype(float); X["window in 15min"]=((mins[q]//5)%3).astype(float); X["minute 0-5 of hour"]=(mins[q]%60<5).astype(float)
    return pd.DataFrame(X),y,q,k
if __name__=="__main__":
    from scipy.stats import mannwhitneyu as mw
    for z0,h in ((1.5,0),(2.0,0),(1.75,3)):
        X,y,q,k=feats(z0,h); half=np.median(q); print(f"--- z>={z0} held {h}: {len(y)} windows, wrong {y.sum()}")
        for c_ in X:
            v=X[c_].values; g=pd.qcut(pd.Series(v).rank(method="first"),5,labels=False).values if len(np.unique(v))>5 else v.astype(int); rt=[100*y[g==u].mean() for u in np.unique(g)]; p=mw(v[y],v[~y]).pvalue; a=[mw(v[y&m],v[~y&m]) for m in (q<half,q>=half)]; auc=[t.statistic/((y&m).sum()*((~y)&m).sum()) for t,m in zip(a,(q<half,q>=half))]
            print(f"  {c_:32s} wrong% by fifth {' '.join(f'{u:4.1f}' for u in rt)}  AUC {auc[0]:.3f}/{auc[1]:.3f} p {p:.1e}")

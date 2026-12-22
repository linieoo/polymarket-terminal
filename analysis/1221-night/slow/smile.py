"""A second fair price from the neighbours: what the last trades of the other strikes (same coin and end) say this strike should cost."""
import numpy as np, pandas as pd, numba as nb, fair, slowall, time; from scipy.special import ndtr, ndtri
t0=time.time(); A=pd.read_pickle("wslowA2.pkl"); A["pyesm"]=np.where(A.yes,A.q,1-A.q); out=[]
@nb.njit(cache=True)
def smile(ts,mk,z,y,w0,qts,qmk,qz,H=7200.,tau=1800.,bw=.8,cap=400):
    """query i: local linear fit of market z' (y) on model z over trades of other markets in the last H seconds"""
    n=len(qts); o=np.full(n,np.nan); W=np.zeros(n); j1=0; m=len(ts)
    for i in range(n):
        while j1<m and ts[j1]<qts[i]-5: j1+=1
        s0=s1=s2=t0=t1=0.; j=j1-1; c=0
        while j>=0 and ts[j]>=qts[i]-H and c<cap:
            if mk[j]!=qmk[i]:
                d=z[j]-qz[i]; w=w0[j]*np.exp(-(qts[i]-ts[j])/tau-.5*(d/bw)**2)
                if w>1e-6: s0+=w; s1+=w*d; s2+=w*d*d; t0+=w*y[j]; t1+=w*d*y[j]; c+=1
            j-=1
        if s0>.3:
            r=.15*s0; m0=t0/s0; md=s1/s0; vd=s2-s0*md*md+r; b=(t1-s0*md*m0+r*1.)/vd; o[i]=m0-b*md; W[i]=s0
    return o,W
for coin in ("btc","eth"):
    F=fair.Fair(slowall.SY[coin]); X=A[A.coin==coin].sort_values("ts",kind="stable"); i=F.idx(X.ts.values); h=(X["T"].values-X.ts.values)/60; sd=np.sqrt(F.var(i,h)); z1=np.log(np.maximum(X.lo.values,1e-9)/X.S.values)/sd; z2=np.where(np.isfinite(X.hi.values),np.log(np.where(np.isfinite(X.hi.values),X.hi.values,1.)/X.S.values)/sd,99.); X=X.assign(z1=z1,z2=z2,p1=np.nan,p2=np.nan,w1=0.,w2=0.); mid=X.market.astype("category").cat.codes.values.astype(np.int64)
    ab=(X.kind=="above").values; py=X.pyesm.values; good=ab&(py>.02)&(py<.98)&(np.abs(z1)<4)
    for T,ix in X.groupby("T").indices.items():
        g=ix[good[ix]]; 
        if len(g)<20: continue
        tr=(X.ts.values[g].astype(float),mid[g],z1[g],-ndtri(py[g]),np.minimum(np.sqrt(np.maximum(X.usd.values[g],1.)/50),2.))
        for a,b,zz in (("p1","w1",z1),("p2","w2",z2)):
            q=ix[np.abs(zz[ix])<5]; o,W=smile(*tr,X.ts.values[q].astype(float),mid[q],zz[q]); X.iloc[q,X.columns.get_loc(a)]=ndtr(-o); X.iloc[q,X.columns.get_loc(b)]=W
    lo=np.where(X.z1<-5,1.,X.p1); hi=np.where(X.z2>5,0.,X.p2); X["fs"]=np.where(X.kind=="above",X.p1,lo-hi); X["fsy"]=np.where(X.yes,X.fs,1-X.fs); out.append(X); print(coin,len(X),"with a neighbour price",np.isfinite(X.fs).mean().round(3),round(time.time()-t0,1),"s")
A=pd.concat(out,ignore_index=True); A["edges"]=A.fsy-A.q-A.feec; A.to_pickle("smile.pkl")
B=A[A.fsy.notna()&(A.q>.03)&(A.q<.98)&(A.lefth>.5)].copy(); ll=lambda p,y:-(y*np.log(np.clip(p,.003,.997))+(1-y)*np.log(np.clip(1-p,.003,.997))); 
for nm,x in [("all",B),("Nov",B[~B.half]),("Dec",B[B.half]),("above",B[B.kind=="above"]),("between",B[B.kind=="between"])]: print(nm,len(x),"log loss: ours %.4f neighbours %.4f price %.4f half-half %.4f"%(ll(x.f,x.won).mean(),ll(x.fsy,x.won).mean(),ll(x.q,x.won).mean(),ll((x.f+x.fsy)/2,x.won).mean()),"| sd neighbours-price %.3f ours-price %.3f"%((x.fsy-x.q).std(),(x.f-x.q).std()))

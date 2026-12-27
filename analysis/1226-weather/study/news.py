"""the market's own price, moved by what a new model run says against the run before: log scores and money, always fitted on earlier days only.
news.py kind T   (T = hours after the start of the run at which we look; only models that can be read by then)"""
import sys
from newsreact import *
from runs import AVAIL
from scipy.optimize import minimize
import sim2, warnings; warnings.filterwarnings("ignore")
fee=lambda c:.01*c*(1-c)
kind=sys.argv[1] if len(sys.argv)>1 else "high"; T=float(sys.argv[2]) if len(sys.argv)>2 else 6.65; MO=[i for i,m in enumerate(SHORT) if m!="nbm" and AVAIL[i]<=T]; NMX=[SHORT[i] for i in MO]
def ext2(ri,m,s,a,b,r0):
    j0,j1=int(max(a,r0)-rt[ri])//3600,int(b-1-rt[ri])//3600
    if j0<0 or j1>83 or j1<=j0: return np.nan
    x=A[ri,m,s,j0:j1+1]; return np.nan if np.isfinite(x).sum()<len(x)-1 else (np.nanmax(x) if kind=="high" else np.nanmin(x))
def data(h_lo=-40,h_hi=9):
    I=meta[(meta.kind==kind)&meta.st.isin(st)&(meta.date>=dt.date(2026,10,20))&meta.w.notna()]; rows=[]
    for ri,r in enumerate(rt):
        oi=np.where(rt==r-43200)[0]
        if not len(oi): continue
        at=r+int(T*3600); h=(at-I.t0)/3600.; x=I[(h>=h_lo)&(h<h_hi)&(I.t1<=r+83*3600)]
        for ev,s,a,b,d,w in zip(x.index,x.st,x.t0,x.t1,x.date,x.w):
            rows.append((ev,r,at,d,s,(at-a)/3600.,int(w),*[ext2(ri,m,si[s],a,b,r)-ext2(oi[0],m,si[s],a,b,r) for m in MO]))
    D=pd.DataFrame(rows,columns=["ev","r","at","d","st","h","w"]+NMX); q=mids(D.ev.values,D["at"].values.astype("int64")); s=q.sum(1); ok=np.isfinite(s)&(s<(1.3 if kind=="high" else 2.2))&(s>.75)&(D[NMX].notna().sum(1)>=3).values; return D[ok].reset_index(drop=True),q[ok]
D,q0=data(); q=np.clip(q0/q0.sum(1,keepdims=True),1e-4,1); ev=D.ev.values; W=D.w.values; r_=np.arange(len(D)); X=np.clip(D[NMX].fillna(0).values,-5,5)
Cx=CC[ev]/np.where(F[ev],1.8,1)[:,None]; mu=(q*Cx).sum(1); var=(q*(Cx-mu[:,None])**2).sum(1)+(.03); Z=np.clip((Cx-mu[:,None])/var[:,None],-4,4)
def tilt(q,Z,X,b,g): a=g*np.log(q)+(X@b)[:,None]*Z; a=a-a.max(1,keepdims=True); p=np.exp(a); return p/p.sum(1,keepdims=True)
def fit(m,ridge=6.):
    n=m.sum(); y=W[m]; qq,zz,xx=q[m],Z[m],X[m]; k=xx.shape[1]; i=np.arange(n)
    def f(v):
        b,g=v[:k],v[k]; a=g*np.log(qq)+(xx@b)[:,None]*zz; a=a-a.max(1,keepdims=True); p=np.exp(a); p/=p.sum(1,keepdims=True); L=-np.log(np.maximum(p[i,y],1e-9)).sum()+ridge*((b-b.mean())**2).sum()*n/500+ridge*(b**2).sum()*n/2000
        e=-p.copy(); e[i,y]+=1; gb=-((e*zz).sum(1)[:,None]*xx).sum(0)+2*ridge*(b-b.mean())*n/500+2*ridge*b*n/2000; gg=-(e*np.log(qq)).sum(); return L,np.r_[gb,gg]
    return minimize(f,np.r_[np.full(k,.05),1.1],jac=True,method="L-BFGS-B").x
ds=np.sort(D.d.unique()); P=np.full(q.shape,np.nan); P1=P.copy(); DL=np.full(len(D),np.nan); dv=D.d.values
if __name__=="__main__":
    for i in range(16,len(ds),3):
        tr=dv<ds[i]-dt.timedelta(days=1); te=np.isin(dv,ds[i:i+3]); v=fit(tr); P[te]=tilt(q[te],Z[te],X[te],v[:-1],v[-1]); DL[te]=X[te]@v[:-1]; P1[te]=tilt(q[te],Z[te],X[te]*0,v[:-1],v[-1])
    full=fit(np.ones(len(D),bool)); print(kind,f"at +{T} h:",len(D),"looks,",D.ev.nunique(),"markets | per degree of change:",dict(zip(NMX,full[:-1].round(2))),"power",round(full[-1],2)); g=np.isfinite(P[:,0]); ls=lambda p:-np.log(np.maximum(p[r_[g],W[g]],1e-4)); a,b,c=ls(q),ls(P1),ls(P); dd=pd.Series(b-c).groupby(dv[g]).mean()
    print(f"log score on later days: market {a.mean():.4f}, sharpened {b.mean():.4f}, with the news {c.mean():.4f}; news gain {1000*(b-c).mean():+.1f}/1000 (t {dd.mean()/dd.std()*len(dd)**.5:.1f}, {(dd>0).sum()}/{len(dd)} days); size of our move: mean {np.nanmean(np.abs(DL)):.2f}, 90% under {np.nanpercentile(np.abs(DL),90):.2f} C")
    sz=np.abs(DL[g]); 
    for lo,hi in ((0,.1),(.1,.2),(.2,.35),(.35,.6),(.6,9)):
        m=(sz>=lo)&(sz<hi); 
        if m.sum()>20: print(f"   move {lo}..{hi}: {m.sum()} looks, gain {1000*(b-c)[m].mean():+.0f}/1000")
    # money
    _a=sys.argv; sys.argv=["x"]; from dayeval import half_spread; sys.argv=_a
    D["kind"]=kind; hs=half_spread(D,q0); bb,aa,has=sim2.quotes(ev,D["at"].values.astype("int64")+60); real=dv>=dt.date(2026,12,18); out=[]
    for nm,cy,cn,ok in (("assumed offers until 16 Dec",q0+hs,1-q0+hs,(dv<dt.date(2026,12,17))),("real offers since 18 Dec",aa,1-bb,real&has.all(1))):
        for e in (.02,.03,.05,.08):
            L=[]
            for yes in (1,0):
                c=cy if yes else cn; pr=P if yes else 1-P; p1=P1 if yes else 1-P1; m=(pr-c-fee(c)>=e)&(pr-p1>.01)&(c>.02)&(c<.96)&ok[:,None]; i,j=np.where(m); L.append(pd.DataFrame(dict(ev=ev[i],mk=j,yes=yes,h=D.h.values[i],c=c[m],p=pr[m],won=(W[i]==j)==bool(yes),d=dv[i],at=D["at"].values[i])))
            L=pd.concat(L).sort_values("at").drop_duplicates(["ev","mk","yes"]); 
            if len(L)<8: continue
            L["e"]=L.won-L.c-fee(L.c); L["r"]=L.e/L.c; dd=L.groupby("d").r.sum(); print(f"  {nm}, edge {e}: {len(L)} bets, paid {L.c.mean():.2f}, said {L.p.mean():.2f}, won {L.won.mean():.2f}, {100*L.e.mean():+.1f}c, {100*L.r.mean():+.0f}% (t {dd.mean()/dd.std()*len(dd)**.5:.1f}, days up {(dd>0).sum()}/{len(dd)}) | Yes {100*L.e[L.yes==1].mean():+.1f}c ({(L.yes==1).sum()}), No {100*L.e[L.yes==0].mean():+.1f}c ({(L.yes==0).sum()})")

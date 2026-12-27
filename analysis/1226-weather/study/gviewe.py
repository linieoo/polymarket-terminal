"""gview.py with the reports known DELAY seconds after their own time (negative: a thermometer that knows them before), 17 December on, every few minutes of the day itself"""
"""What the newest forecasts say of a day's highest and lowest, at any minute: Google's hourly runs alone or mixed with the nine public models.
Everything that is fitted (weights, life of the present error, shift and spread by hour) comes from earlier days only.
gview.py RUNS.npz OUT.pkl alone|mix|share=.6 [step minutes] [extra delay s] -> rows every few minutes: ev-ready columns st d kind h tau mu sd sh fa M D y run age"""
import sys; ARG=sys.argv; sys.argv=["x"]
from curve import *
import gruns, day as old
from multiprocessing import Pool
from scipy.optimize import nnls, least_squares
PH=old.PH; DF=59; O=hourly(); US=np.array([s[0]=="K" for s in st])
def available(t,extra=120):
    """when each of Google's runs could be read: as measured since mid November where the files are the first ones, else the usual delay"""
    L=pd.read_csv("late.csv").set_index("start")["last"]; h=np.array([(L.get(int(r),0)-r)/3600 for r in t]); usual=np.where(t%21600==0,7.05,6.4); return t+np.where((h>5)&(h<10),h,usual)*3600+extra
class Model:
    def __init__(self,name,T,t,av,reach):
        self.name,self.T,self.t=name,T,t; self.reach=reach; o=np.argsort(av,kind="stable"); self.av=av[o]; self.best=np.maximum.accumulate(o); far=o[reach[o]>=83]; self.avf=av[far]; self.bestf=np.maximum.accumulate(far) if len(far) else far
        E=np.full((len(st),NT),np.nan,"float32")
        for i in np.where(t%43200==0)[0]:
            j=(t[i]-T00)//3600+np.arange(12,24); ok=(j>=0)&(j<NT); E[:,j[ok]]=O[:,j[ok]]-T[i][:,np.arange(12,24)[ok]]
        q=.5**(1/15.); D=NT//24; x=E.reshape(len(st),D,24); s=np.zeros((len(st),24)); w=s.copy(); b=np.zeros((D+1,len(st),24),"float32")
        for d in range(D): f=np.isfinite(x[:,d]); s=q*s+np.where(f,x[:,d],0); w=q*w+f; b[d+1]=s/(w+4.)
        j=((t-T00)//3600)[:,None]; h=np.arange(24)[None]; self.B=b[np.clip((j-1-h)//24+1,0,D),:,h].transpose(0,2,1)
    def newest(self,taus,last):
        """index of the newest run that can be read at each of the times and reaches the hour ``last`` (-1: none)"""
        k=np.searchsorted(self.av,taus,side="right")-1; i=np.where(k>=0,self.best[np.maximum(k,0)],-1); short=(i>=0)&((last-self.t[np.maximum(i,0)])//3600>self.reach[np.maximum(i,0)])
        if short.any(): k=np.searchsorted(self.avf,taus,side="right")-1; f=np.where(k>=0,self.bestf[np.maximum(k,0)],-1); f=np.where((f>=0)&((last-self.t[np.maximum(f,0)])//3600<=83),f,-1); i=np.where(short,f,i)
        return i
    def look(self,si,taus,j0,n,last,ot,ov,sees):
        """x[tau, 25] corrected values at the day's full hours, p[tau, 2] present error, run index"""
        i=self.newest(taus,last); ii=np.maximum(i,0); jr=(self.t[ii]-T00)//3600; k=j0-jr[:,None]+np.arange(n)[None]; ok=(k>=0)&(k<84)&(i>=0)[:,None]; kk=np.clip(k,0,83); x=np.full((len(taus),25),np.nan,"float32"); x[:,:n]=np.where(ok,self.T[ii[:,None],si,kk]+self.B[ii][:,si][:,(j0+np.arange(n))%24],np.nan)
        u=(ot[None]-self.t[ii][:,None])/3600.; f=np.clip(np.floor(u).astype(int),0,82); g=u-f; c=self.T[ii,si]; r=np.arange(len(taus))[:,None]; e=np.where(sees&(u>=0)&(u<83)&(i>=0)[:,None],ov[None]-(c[r,f]*(1-g)+c[r,f+1]*g)-self.B[ii,si][r,((ot[None]-T00)//3600)%24],np.nan)
        fin=np.isfinite(e); cnt=fin.sum(1); z=np.where(fin,e,0); lastj=e.shape[1]-1-np.argmax(fin[:,::-1],1); p=np.stack([np.where(cnt>0,e[np.arange(len(taus)),lastj],np.nan),np.where(cnt>0,z.sum(1)/np.maximum(cnt,1),np.nan)],1); return x,p.astype("float32"),i
import os
DELAY=int(os.environ.get('DELAY','480')); NEW=dt.date.fromisoformat(os.environ.get('NEWDAY','2026-12-17'))
def one_day(models,si,d,taus,delay=DELAY):
    s=st[si]; ot,ov=G[s]; a,b=local_day(s,d); io=(ot>=a)&(ot<b); tt,vv=ot[io],ov[io]
    if len(tt)<16: return None
    j0=-(-(a-T00)//3600); n=min((b-1-T00)//3600-j0+1,25); w=(ot>taus[0]-5*3600)&(ot<=taus[-1]-min(delay,0)); ro,rv=ot[w],ov[w]; seen=taus-delay; sees=(ro[None]<=seen[:,None])&(ro[None]>seen[:,None]-3*3600); L=np.searchsorted(ot,seen,side="right"); tl=np.where(L>0,ot[np.maximum(L-1,0)],0); sees&=(taus-tl<2.2*3600)[:,None]
    got=[m.look(si,taus,j0,n,b-1,ro,rv,sees) for m in models]; X=np.stack([g[0] for g in got],1); P=np.stack([g[1] for g in got],1); tm=T00+(j0+np.arange(25))*3600; left=(tm[None]>taus[:,None]-delay)&(np.arange(25)<n)[None]; c=np.searchsorted(tt,seen,side="right"); mx=np.maximum.accumulate(vv); mn=np.minimum.accumulate(vv); rmx=np.maximum.accumulate(vv[::-1])[::-1]; rmn=np.minimum.accumulate(vv[::-1])[::-1]; m_=len(tt)
    return dict(a=a,X=X,P=P,left=left,tm=tm,tl=tl,M=np.where(c>0,mx[np.maximum(c-1,0)],np.nan),m=np.where(c>0,mn[np.maximum(c-1,0)],np.nan),rx=np.where(c<m_,rmx[np.minimum(c,m_-1)],np.nan),rn=np.where(c<m_,rmn[np.minimum(c,m_-1)],np.nan),mx=vv.max(),mn=vv.min(),run=got[-1][2],y=np.array([O[si,j] if j<NT else np.nan for j in range(j0,j0+25)]))
def sds(Sp,si,run,t,a,left,c2):
    """Google's own spread at the hour where the curve is highest / lowest"""
    n=len(run); ok=run>=0; r=np.maximum(run,0); k=(a+3599)//3600-t[r]//3600; kk=np.clip(k[:,None]+np.arange(25)[None],0,83); s=Sp[r[:,None],si,kk]; z=np.where(left,c2,np.nan); some=np.isfinite(z).any(1); hi=np.argmax(np.where(np.isfinite(z),z,-1e9),1); lo=np.argmin(np.where(np.isfinite(z),z,1e9),1); q=np.arange(n); return np.where(some&ok,s[q,hi],np.nan),np.where(some&ok,s[q,lo],np.nan)
def make(fn,mode,extra=120):
    T,t,stats,_=gruns.load(fn); reach=np.where(t%21600==0,83,48); g=Model("google",T[:,0],t,available(t,extra),reach); Sp=((T[:,stats.index("p90")]-T[:,stats.index("p10")])/2.563).astype("float32") if "p90" in stats else np.full(T[:,0].shape,np.nan,"float32"); ms=[]
    if mode!="alone": z=np.load("runs.npz"); ms=[Model(m,z["A"][:,i],z["t"],z["t"]+(AVAIL[i]*3600+120).astype("int64"),np.full(len(z["t"]),83)) for i,m in enumerate(SHORT)]
    return ms+[g],Sp
def mixed(X,w):
    """X[row, model, ...], w[model] or w[row, model]: weighted mean of the models that are there"""
    f=np.isfinite(X); ww=(w if w.ndim==2 else w[None]).reshape((-1,X.shape[1])+(1,)*(X.ndim-2))*f; q=ww.sum(1); return np.where(q>.3,(np.where(f,X,0)*ww).sum(1)/np.maximum(q,1e-9),np.nan)
def fit_all(R,X,P,Y,left,up,sp,tr,names,mode):
    """R: training table (si di h rx rn); everything the forecast needs"""
    LC=np.digitize(R.h.values,[-24,-12,0]); us=US[R.si.values]; gi=len(names)-1; base=[i for i,m in enumerate(names) if m not in("nbm","google")]; nb=names.index("nbm") if "nbm" in names else None; W=np.zeros((2,4,len(names)))
    def lsq(sel,mods,ridge):
        ok=sel[:,None]&left&np.isfinite(Y)&np.isfinite(X[:,mods]).all(1); y=Y[ok]; k=len(mods); w0=np.full(k,1/k)
        if len(y)<3000: return w0
        x=np.stack([X[:,m][ok] for m in mods],1); c=x.mean(1); Z=x-c[:,None]; n=len(y); S=Z.T@Z/n; lam=ridge*np.trace(S)/k*np.eye(k); v=Z.T@(y-c)/n+lam@w0; L=np.linalg.cholesky(S+lam); return nnls(np.vstack([L.T,1e2*np.ones(k)]),np.concatenate([np.linalg.solve(L,v),[1e2]]))[0]
    for l in range(4):
        for u in (0,1):
            if mode=="alone": W[u,l,0]=1; continue
            mods=base+([nb] if u else [])+([gi] if mode=="mix" else []); w=lsq(tr&(LC==l)&(us if u else True),mods,.15*(3 if u else 1))
            if mode=="mix": W[u,l,mods]=w
            else: sh=float(mode.split("=")[1]); W[u,l,mods]=w*(1-sh); W[u,l,gi]=sh
    w=W[us.astype(int),LC]; c=mixed(X,w); e0,e3=(np.nan_to_num(mixed(P[:,:,k:k+1],w)[:,0]) for k in (0,1)); g=tr[:,None]&left&np.isfinite(Y)&np.isfinite(c); r,k=np.where(g); q=np.random.default_rng(1).choice(len(r),min(len(r),150000),replace=False); r,k=r[q],k[q]; y=(Y-c)[r,k]; u=up[r,k]
    f=least_squares(lambda p:np.clip(y-PH(u,p[:3])*e0[r]-PH(u,[p[3],p[4],p[2]])*e3[r],-6,6),[.05,.8,3.,.2,-.1],bounds=([-1,-1,.5,-1,-2],[1,2,15,1,2])).x; echo=PH(up,f[:3])*e0[:,None]+PH(up,[f[3],f[4],f[2]])*e3[:,None]; c2=np.where(left,c+echo,np.nan); some=np.isfinite(c2).any(1); hh=R.h.values+36; out=dict(W=W,f=f)
    for kk,(kind,fx,yy) in enumerate((("high",np.nanmax,R.rx.values),("lowe",np.nanmin,R.rn.values))):
        mu=np.where(some,fx(np.where(some[:,None],c2,0),1),np.nan); z=[np.ones(len(R)),np.nan_to_num(sp[:,kk],nan=.8)]
        if mode!="alone": each=np.where(left[:,None],X[:,base]+echo[:,None],np.nan); z.append(np.nan_to_num(np.nanstd(fx(each,2),1),nan=.8))
        z=np.stack(z,1); d=yy-mu; ok=tr&np.isfinite(d); sh=np.full(DF,np.nan); cf=np.zeros((DF,z.shape[1]))
        for h in range(DF):
            q=ok&(np.abs(hh-h)<=1)
            if q.sum()<150: continue
            x=np.clip(d[q],-8,8); sh[h]=np.mean(x) if h<30 else np.median(x)*.5+np.mean(x)*.5; e=np.abs(x-sh[h])*1.2533; k=z.shape[1]; m=e.mean(); zz=z[q]; pr=3*np.sqrt(k); cf[h],_=nnls(np.vstack([zz,pr*np.diag(zz.mean(0))]),np.concatenate([e,pr*np.full(k,m/k)]))
        bad=np.isnan(sh); I=np.arange(DF)
        if bad.any() and (~bad).any(): sh=np.interp(I,I[~bad],sh[~bad]); cf=np.stack([np.interp(I,I[~bad],cf[~bad,m]) for m in range(cf.shape[1])],1)
        out[kind]=(sh,cf)
    return out
def views(o,q,si,h,Sp,t,names,mode):
    """apply the numbers o to one airport's day q at local hours h (with fractions): (mu, sd) for high and low"""
    LC=np.digitize(h,[-24,-12,0]); w=o["W"][int(US[si]),LC]; c=mixed(q["X"],w); e0,e3=(np.nan_to_num(mixed(q["P"][:,:,k:k+1],w)[:,0]) for k in (0,1)); up=(q["tm"][None]-q["tl"][:,None])/3600.; f=o["f"]; echo=PH(up,f[:3])*e0[:,None]+PH(up,[f[3],f[4],f[2]])*e3[:,None]; c2=np.where(q["left"],c+echo,np.nan); some=np.isfinite(c2).any(1); sp=sds(Sp,si,q["run"],t,q["a"],q["left"],c2); hh=h+36; I=np.arange(DF); out={}
    for kk,(kind,fx) in enumerate((("high",np.nanmax),("lowe",np.nanmin))):
        mu=np.where(some,fx(np.where(some[:,None],c2,0),1),np.nan); sh,cf=o[kind]; z=[np.ones(len(h)),np.nan_to_num(sp[kk],nan=.8)]
        if mode!="alone": base=[i for i,m in enumerate(names) if m not in("nbm","google")]; each=np.where(q["left"][:,None],q["X"][:,base]+echo[:,None],np.nan); z.append(np.nan_to_num(np.nanstd(fx(each,2),1),nan=.8))
        out[kind]=(mu+np.interp(hh,I,sh),np.maximum(sum(np.interp(hh,I,cf[:,m])*z[m] for m in range(len(z))),.12))
    return out
def _stage1(a):
    si,days=a; rows=[]; hs=np.arange(-36,23)
    for d in days:
        a0,_=local_day(st[si],d); q=one_day(MS,si,d,a0+hs*3600)
        if q is None: continue
        c=np.where(q["left"],q["X"][:,-1],np.nan); sp=sds(SP,si,q["run"],MS[-1].t,q["a"],q["left"],c); rows.append((np.full(len(hs),si),np.full(len(hs),(d-dt.date(2026,10,1)).days),hs,q["rx"],q["rn"],q["X"],q["P"],np.tile(q["y"],(len(hs),1)),q["left"],(q["tm"][None]-q["tl"][:,None])/3600.,np.stack(sp,1)))
    return [np.concatenate(x) for x in zip(*rows)] if rows else None
def _stage2(a):
    si,days,step=a; out=[]
    for d in days:
        di=(d-dt.date(2026,10,1)).days; o=next((x for lo,hi,x in FITS if lo<=di<hi),None)
        if o is None: continue
        h=np.arange(-1 if d<NEW else 0,22.999,1. if d<NEW else step/60)
        a0,_=local_day(st[si],d); taus=(a0+np.round(h*3600)).astype("int64"); q=one_day(MS,si,d,taus)
        if q is None: continue
        v=views(o,q,si,h,SP,MS[-1].t,[m.name for m in MS],MODE)
        for k in ("high","lowe"):
            mu,sd=v[k]; g=np.isfinite(mu); hi=k=="high"; out.append(pd.DataFrame(dict(si=np.int16(si),di=np.int16(di),kind=k,h=h[g].astype("float32"),tau=taus[g],a=q["a"],mu=mu[g].astype("float32"),sd=sd[g].astype("float32"),y=(q["rx"] if hi else q["rn"])[g].astype("float32"),M=(q["M"] if hi else q["m"])[g].astype("float32"),D=np.float32(q["mx"] if hi else q["mn"]),run=q["run"][g].astype("int32"))))
    return pd.concat(out) if out else None
def station_fix(D):
    """each airport's own remaining error and its size, from days that are over; at full hours, then carried to the minutes between"""
    F=D[np.abs(D.h-np.round(D.h))<1e-3].copy(); F["h"]=np.round(F.h).astype(int); F=old.station_fix(F)[["si","di","kind","h","sh","fa"]]; D=D.copy(); D["hf"]=np.floor(D.h+1e-3).astype(int); F=F.rename(columns={"h":"hf"}); return D.merge(F,on=["si","di","kind","hf"],how="left").drop(columns="hf")
if __name__=="__main__":
    t0=time.time(); fn,out,MODE=ARG[1:4]; step=float(ARG[4]) if len(ARG)>4 else 15; extra=int(ARG[5]) if len(ARG)>5 else 120; MS,SP=make(fn,MODE,extra); t=MS[-1].t; names=[m.name for m in MS]; first=max(MS[0].t.min(),t.min())+2*86400; days=[d for d in (dt.date(2026,10,1)+dt.timedelta(days=i) for i in range(88)) if dt.datetime(d.year,d.month,d.day,tzinfo=dt.timezone.utc).timestamp()>=first]; S=[i for i,s in enumerate(st) if s in G and np.isfinite(MS[-1].T[:,i]).any()]
    with Pool(4) as p: parts=[x for x in p.map(_stage1,[(i,days) for i in S]) if x is not None]
    si,di,h,rx,rn,X,P,Y,left,up,sp=(np.concatenate(x) for x in zip(*parts)); R=pd.DataFrame(dict(si=si,di=di,h=h,rx=rx,rn=rn)); print(len(R),"training rows",round(time.time()-t0),"s"); FITS=[]; lo=di.min()+10
    for s in range(lo,di.max()+1,7): FITS.append((s,s+7,fit_all(R,X,P,Y,left,up,sp,di<s-1,names,MODE)))
    o=FITS[-1][2]; print("last fit | weights",{l:{names[m]:round(float(o["W"][0,l,m]),2) for m in np.argsort(-o["W"][0,l])[:5] if o["W"][0,l,m]>.02} for l in range(4)},"| US",{names[m]:round(float(o["W"][1,3,m]),2) for m in np.argsort(-o["W"][1,3])[:5]},"| error life",o["f"].round(2),"| spread",{h-36:o["high"][1][h].round(2).tolist() for h in (6,24,36,44,50)},round(time.time()-t0),"s")
    pd.to_pickle((FITS,names),out.replace(".pkl","_fit.pkl")); del X,P,Y,parts
    with Pool(4) as p: D=pd.concat([x for x in p.map(_stage2,[(i,days,step) for i in S]) if x is not None],ignore_index=True)
    D=station_fix(D); D["st"]=np.array(st)[D.si.values]; D["d"]=np.array([dt.date(2026,10,1)+dt.timedelta(days=i) for i in range(100)])[D.di.values]; D["age"]=((D.tau-t[D.run.values])/3600.).astype("float32"); D["since"]=((D.tau-available(t,extra)[D.run.values])/60.).astype("float32"); D=D[D.d>=NEW].reset_index(drop=True); D.to_pickle(out)
    F=D[np.abs(D.h-np.round(D.h))<1e-3]
    for k in ("high","lowe"):
        g=F[F.kind==k]; f=np.fmax if k=="high" else np.fmin; b=(g.D-f(g.M,g.mu+g.sh)).abs(); z=(g.y-g.mu-g.sh)/(g.sd*g.fa); T_=b.groupby(np.round(g.h)).mean(); print(f"{MODE} {k}: days {g.d.min()} to {g.d.max()}, mean abs error by local hour",{int(x):round(float(T_[x]),2) for x in range(-36,23,4) if x in T_.index},"| z",round(float(z.std()),2))
    print(len(D),"rows",round(time.time()-t0),"s")

"""Every offer in Bitcoin's 5- and 15-minute windows, 17-21 December: our own recording of the live books once a second (1,504 windows). Which correction of our price tells real bargains from false ones: the futures price (BETA of its lead) or our usual gap to the middle of the book (LAM of it)?  Plain profit, fee 0.05."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, fix15, glob, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
FEE=.05; fe=lambda p:FEE*p*(1-p)
def lead(X):
    fs=sorted(glob.glob("/home/user/audit/d/futs/BTCUSDT-202612*.npy")); t0=int(pd.Timestamp(fs[0][-12:-4]).timestamp()); F=pd.Series(np.concatenate([np.load(f) for f in fs])).ffill().bfill().values; t=np.arange(t0,t0+len(F)); k=t<X.end-5; t=t[k]; b=np.log(F[k])-np.log(X(t)); cs=np.r_[0,np.cumsum(b)]; i=np.arange(len(b)); a=np.maximum(i-300,0); d=b-(cs[i]-cs[a])/np.maximum(i-a,1); d[:300]=0.; return t0,d
def load(series):
    st_=int(series[:-1])*60; F=pd.read_pickle("/home/user/audit/work/Fall.pkl"); F=F[F.series==series].sort_values("ts").drop_duplicates(["start","ts"]).dropna(subset=["a1p","b1p"]); F=F[(F.a1p>F.b1p)&(F.book_age_ms<3000)]; F["t"]=(F.ts//1000).astype(int); F=F.drop_duplicates(["start","t"])
    G=fix15.Fix15("btc",cut="2026-12-10") if series=="15m" else fix15.Fix15("btc",cut="2026-12-10",step=300,lefts=[1.5,2,3,4,4.9]); X=G.X; F=F[F.t<X.end-1000]; A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); st=np.sort(F.start.unique()); st=st[st+st_<X.end-60]; F=F[F.start.isin(st)]; K=pd.Series(A(st),st); W=pd.Series(A(st+st_)>=K.values,st); t0,d=lead(X); T=F.start.values+st_-40.; S=X(F.t.values-1); dv=d[np.clip(F.t.values-1-t0,0,len(d)-1)]; KK=F.start.map(K).values
    for b in BETAS: F[f"f{b}"]=G.up(F.t.values.astype(float),T,KK,S*np.exp(b*dv))
    F["win"]=F.start.map(W).values; F["left"]=(T-F.t)/60; F["dev"]=dv*1e4; return F
BETAS=(0.,.5,1.)
def usual(t,f,mid,W=300.,skip=3.,least=20):
    g=f-mid; cs=np.r_[0,np.cumsum(g)]; lo=np.searchsorted(t,t-W); hi=np.maximum(np.searchsorted(t,t-skip,side="right"),lo); n=hi-lo; return np.where(n>=least,(cs[hi]-cs[lo])/np.maximum(n,1),np.nan)
def run(a):
    F,o=a; b,lam,m,late=o["b"],o["lam"],o["m"],o["late"]; lo,hi=o["lim"]; R=[]
    for s,g in F.groupby("start",sort=False):
        t=g.t.values.astype(float); A,B=g.a1p.values,g.b1p.values; f=g[f"f{b}"].values; mid=(A+B)/2; left=g.left.values; win=bool(g.win.iloc[0]); u=usual(t,f,mid) if lam else 0.; fc=f-lam*np.nan_to_num(u); n=len(t); j=np.searchsorted(t,t+late); okj=(j<n); j=np.minimum(j,n-1); okj&=t[j]-t<=late+1
        for y in (1,0):
            ask,bid,fv,us=(A,B,fc,g.a1s.values) if y else (1-B,1-A,1-fc,g.b1s.values); en=(fv-ask-fe(ask)>=m)&(ask>=.15)&(ask<=.95)&(left>=lo)&(left<=hi)&okj&(ask[j]<=ask+1e-9)&(fv-ask[j]-fe(ask[j])>=m); ex=(bid-fe(bid)>=fv-.01)&(left>=.5)&okj&(bid[j]>=bid-1e-9); pos=cost=0.; last=-1e9; k=0; rec=None
            for i in np.nonzero(en|ex)[0]:
                q=j[i]
                if pos>0 and ex[i]: rec[4]+=pos*(bid[q]-fe(bid[q]))-cost; pos=cost=0.; continue
                if not en[i] or pos>0 or k>=10 or t[i]<last+60: continue
                z=min(20.,us[q]*ask[q]); 
                if z<1 or z/ask[q]<5: continue
                pos=z/ask[q]; cost=pos*(ask[q]+fe(ask[q])); last=t[i]; k+=1; w=lambda h:np.interp(t[q]+h,t,mid if y else 1-mid)-ask[q]-fe(ask[q]); rec=[s,y,ask[q],z,0.,w(5),w(60),(win==bool(y))-ask[q]-fe(ask[q])]; R.append(rec)
            if pos>0: rec[4]+=pos*(win==bool(y))-cost
    return pd.DataFrame(R,columns=["s","y","ask","put","pl","m5","m60","held"])
def c(x,s): g=x.groupby(s).agg(["sum","size"]); m=x.mean(); return f"{100*m:+5.2f}c (t {m/max(np.sqrt(((g['sum']-g['size']*m)**2).sum())/len(x),1e-9):+4.1f})"
if __name__=="__main__":
    for series,lim in (("15m",(1.5,13.)),("5m",(1.,4.6))):
        F=load(series); nd=F.start.nunique()*int(series[:-1])/1440; mid=(F.a1p+F.b1p)/2; y=F.win.astype(float); k=(mid>.05)&(mid<.95); print("==",series,F.start.nunique(),"windows,",round(nd,1),"days; log loss: market",round(-(y*np.log(mid)+(1-y)*np.log(1-mid))[k].mean(),4),*(f"ours with {b:g} of the futures' lead {-(y*np.log(p)+(1-y)*np.log(1-p))[k].mean():.4f}" for b in BETAS for p in [F[f'f{b}'].clip(.005,.995)]),"| spread",round(100*(F.a1p-F.b1p).mean(),1),"c",flush=True)
        J=[dict(b=b,lam=l,m=m,late=q,lim=lim) for m in (.02,.04) for l in (0.,1.) for b in BETAS for q in (0,1,2)]
        with ProcessPoolExecutor(4) as ex:
            for o,P in zip(J,ex.map(run,[(F,o) for o in J])):
                if len(P)<5: print(o,len(P)); continue
                g=P.groupby("s").pl.sum(); print(f"  {100*o['m']:.0f}c, usual gap {o['lam']:.0f}, futures {o['b']:.1f}, {o['late']} s late: {len(P)/nd:5.0f} buys ${P.put.sum()/nd:5.0f} a day, plain {P.pl.sum()/nd:+7.1f} a day (t {g.sum()/max((g**2).sum()**.5,1e-9):+.1f}) = {100*P.pl.sum()/P.put.sum():+5.1f}% | middle after 5 s {c(P.m5,P.s)}, 60 s {c(P.m60,P.s)}, held to the end {c(P.held,P.s)}",flush=True)

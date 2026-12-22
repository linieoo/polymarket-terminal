"""Bitcoin's 5- and 15-minute windows, every offer of our own recording once a second (17-21 December), buys HELD to the end instead of sold: a sale costs the fee of 0.05 a second time.
books16.py: rule by futures' lead (b), usual gap (lam), margin (m), delay (late s), one $20 order a side or several"""
import sys, books15 as b, numpy as np, pandas as pd, pickle, os, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
FEE=.05; fe=lambda p:FEE*p*(1-p)
b.BETAS=(0.,.5,1.,1.5)
def run(a):
    F,o=a; be,lam,m,late,usd,both=o["b"],o["lam"],o["m"],o["late"],o.get("usd",20.),o.get("both",0); lo,hi=o["lim"]; q0,q1=o.get("q",(.15,.95)); R=[]
    for s,g in F.groupby("start",sort=False):
        t=g.t.values.astype(float); A,B=g.a1p.values,g.b1p.values; f=g[f"f{be}"].values; mid=(A+B)/2; left=g.left.values; win=bool(g.win.iloc[0]); u=b.usual(t,f,mid,skip=o.get("skip",3.),W=o.get("W",300.)) if lam else 0.; fc=f-lam*np.nan_to_num(u); n=len(t); j=np.searchsorted(t,t+late); okj=(j<n); j=np.minimum(j,n-1); okj&=t[j]-t<=late+1; f0=g["f0.0"].values-lam*(np.nan_to_num(b.usual(t,g["f0.0"].values,mid)) if lam and both else 0.)
        got=set()
        for y in (1,0):
            ask,fv,us,fz=(A,fc,g.a1s.values,f0) if y else (1-B,1-fc,g.b1s.values,1-f0); en=(fv-ask-fe(ask)>=m)&(ask>=q0)&(ask<=q1)&(left>=lo)&(left<=hi)&okj&(ask[j]<=ask+1e-9)
            if both: en&=fz-ask-fe(ask)>=m
            k=np.nonzero(en)[0]
            if len(k)==0: continue
            i=k[0]; q=j[i]; z=min(usd,us[q]*ask[q])
            if z<1: continue
            w=lambda h:np.interp(t[q]+h,t,mid if y else 1-mid)-ask[q]-fe(ask[q]); R.append((s,y,ask[q],z,left[i],fv[i]-ask[i]-fe(ask[i]),w(5),w(60),(win==bool(y))-ask[q]-fe(ask[q])))
    P=pd.DataFrame(R,columns=["s","y","ask","put","left","gap","m5","m60","held"]); P["pl"]=P.put/P.ask*P.held; return P
def st(x,s): 
    g=x.groupby(s).agg(["sum","size"]); m=x.mean(); return f"{100*m:+5.2f}c (t {m/max(np.sqrt(((g['sum']-g['size']*m)**2).sum())/len(x),1e-9):+4.1f})"
def get(series):
    fn=f"/home/user/audit/work/b16-{series}.pkl"
    if not os.path.exists(fn): b.load(series).to_pickle(fn)
    return pd.read_pickle(fn)
LIM={"5m":(1.,4.6),"15m":(1.5,13.)}
if __name__=="__main__":
    with ProcessPoolExecutor(2) as ex: D=dict(zip(("5m","15m"),ex.map(get,("5m","15m"))))
    for series in ("5m","15m"):
        F=D[series]; nd=F.start.nunique()*int(series[:-1])/1440; J=[dict(b=be,lam=l,m=m,late=q,lim=LIM[series]) for l in (0.,1.) for m in (.02,.04,.06) for be in (0.,1.,1.5) for q in (0,1,2)]
        print("==",series,F.start.nunique(),"windows",round(nd,1),"days",flush=True)
        with ProcessPoolExecutor(4) as ex:
            Z={tuple(o[k] for k in ("lam","m","b","late")):P for o,P in zip(J,ex.map(run,[(F,o) for o in J]))}
        for l in (0.,1.):
            for m in (.02,.04,.06):
                for be in (0.,1.,1.5):
                    print(f"  usual gap {l:.0f}, {100*m:.0f}c, futures {be:.1f} | "+" | ".join(f"{q} s late {len(P)/nd:4.0f} buys, middle after 5 s {100*P.m5.mean():+5.2f}c, held {st(P.held,P.s)}, {P.pl.sum()/nd:+6.0f} $/day" if len(P)>5 else "-" for q in (0,1,2) for P in [Z[l,m,be,q]]),flush=True)

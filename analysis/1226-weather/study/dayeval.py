"""our day model against the market, hour by hour: log scores, pooled weights (fitted on the other half), money on assumed and on real offers.  dayeval.py [day.pkl]"""
from base import *
import warnings; warnings.filterwarnings("ignore")
from scipy.optimize import minimize
from scipy.stats import t as tdist
from newsreact import mids, E, meta
import sim2
fee=lambda c:.01*c*(1-c); LO=np.array([[b[0] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float); HI=np.array([[b[1] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float); FU=np.array([e["unit"]=="F" for e in E]); DF=8; CC=np.sqrt((DF-2)/DF)
def chances(x,wide=1.,shift=0.):
    """x: rows with ev, mu, sd, M, kind -> n x 11"""
    ev=x.ev.values; f=FU[ev]; hi_=(x.kind=="high").values; mu=x.mu.values+x.sh.values+shift; sd=np.maximum(x.sd.values*x.fa.values*wide,.1); m=np.where(f,mu*1.8+32,mu); s=np.where(f,sd*1.8,sd)
    M=np.where(np.isfinite(x.M),half_up(np.where(f,x.M*1.8+32+1e-9,x.M)),np.where(hi_,-1e9,1e9)); lo=np.where(LO[ev]<=-900,-1e9,LO[ev]-.5); hi=np.where(HI[ev]>=900,1e9,HI[ev]+.5); c=lambda y:tdist.cdf((y-m[:,None])/s[:,None]/CC,DF)
    up=np.where(M[:,None]<=hi,c(hi),0)-np.where(M[:,None]<=lo,c(lo),0); dn=np.where(M[:,None]>=lo,1-c(lo),0)-np.where(M[:,None]>=hi,1-c(hi),0); return np.where(hi_[:,None],up,dn)
def pool(pm,q,x):
    a=x[0]*np.log(np.maximum(pm,1e-5))+x[1]*np.log(np.maximum(q,1e-5)); a-=a.max(1,keepdims=True); p=np.exp(a); return p/p.sum(1,keepdims=True)
def fit(pm,q,W):
    r=np.arange(len(W)); f=minimize(lambda x:-np.log(np.maximum(pool(pm,q,x)[r,W],1e-9)).mean(),[.3,.8],method="Nelder-Mead"); return f.x
def load(fn="day.pkl"):
    D=pd.read_pickle(fn); I=meta[meta.st.notna()]; key={(k,s,d):i for i,k,s,d in zip(I.index,I.kind,I.st,I.date)}; D["ev"]=[key.get(x,-1) for x in zip(D.kind,D.st,D.d)]; D=D[(D.ev>=0)].copy(); D["w"]=meta.w.reindex(D.ev).values; D=D[D.w.notna()&np.isfinite(LO[D.ev.values]).all(1)].reset_index(drop=True); D["w"]=D.w.astype(int); return D
SPR={}
def half_spread(D,q):
    """half the usual spread by kind, unit, price and time (from the recorded books)"""
    z=np.load("quotes.npz"); H=z["H"]; mid=(z["QB"]+z["QA"])/2; sp=z["QA"]-z["QB"]; hi=(meta.kind.reindex(range(len(E)))=="high").values; b=np.array([0,.02,.05,.1,.2,.35,.5,.65,.8,.9,.96,1.0001]); out=np.full(q.shape,np.nan)
    for hh in (True,False):
        for f in (True,False):
            I=(hi==hh)&(FU==f); T=np.array([[np.nanmedian(np.where((mid[I][:,:,k]>b[i])&(mid[I][:,:,k]<=b[i+1]),sp[I][:,:,k],np.nan)) for i in range(11)] for k in range(len(H))])
            r=((D.kind=="high").values==hh)&(FU[D.ev.values]==f); k=np.abs(D.h.values[:,None]-H[None]).argmin(1); i=np.clip(np.digitize(q,b)-1,0,10); out[r]=T[k[r][:,None],i[r]]/2
    return out
MINR=int(sys.argv[2]) if len(sys.argv)>2 else 150
CL=[(-36,-30),(-30,-24),(-24,-18),(-18,-12),(-12,-6),(-6,0),(0,3),(3,6),(6,9),(9,12),(12,15),(15,18),(18,23)]
if __name__=="__main__":
    D=load(sys.argv[1] if len(sys.argv)>1 else "day.pkl"); ev=D.ev.values; q=mids(ev,D.tau.values.astype("int64")); s=q.sum(1); PM=chances(D); real=(D.d>=dt.date(2026,12,18)).values; b,a,has=sim2.quotes(ev,D.tau.values.astype("int64")+60); res=[]
    for kind in ("high","lowe"):
        print("\n==",{"high":"HIGHEST","lowe":"LOWEST"}[kind]); K=(D.kind==kind).values
        for h0,h1 in CL:
            g=K&(D.h.values>=h0)&(D.h.values<h1)&np.isfinite(s)&(s<(1.3 if kind=="high" else 2.2))&(s>.8)
            if g.sum()<MINR: continue
            x=D[g]; Q=np.clip(q[g]/s[g][:,None],1e-4,1); W=x.w.values; r=np.arange(len(x)); d=x.d.values; one=lambda p:-np.log(np.maximum(p[r,W],1e-4)).mean(); ds=np.sort(np.unique(d)); half=np.isin(d,ds[::2]) if len(ds)<14 else d<ds[len(ds)//2]
            wd=min((one(chances(x,c)),c) for c in (.75,.85,1.,1.15,1.3,1.5))[1]; pm=chances(x,wd); xa,xb=fit(pm[half],Q[half],W[half]),fit(pm[~half],Q[~half],W[~half]); p=np.where(half[:,None],pool(pm,Q,xb),pool(pm,Q,xa)); sa=pool(pm,Q,[0,1.]); n=x.ev.nunique(); nm=-np.log(np.maximum(sa[r,W],1e-4))+np.log(np.maximum(p[r,W],1e-4)); byd=pd.Series(nm).groupby(d).mean(); cc=np.where(np.arange(11)[None]>=0,np.nan,0)
            print(f"hours {h0:3d}..{h1:3d}: {n:4d} markets | score: model {one(pm):.3f}, market {one(Q):.3f}, both {one(p):.3f}, gain {1000*nm.mean():+.0f}/1000 (t {byd.mean()/byd.std()*len(byd)**.5:.1f}) | weights {xa[0]:.2f}/{xa[1]:.2f}, {xb[0]:.2f}/{xb[1]:.2f}, width x{wd}")
            res.append((kind,h0,h1,x.index.values,p,pm,Q))
    pd.to_pickle(res,"dayeval.pkl")
    # money: first time in the window that a side is cheap enough
    hs=half_spread(D,q)
    for kind in ("high","lowe"):
        for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,9),(9,12),(12,15),(15,23)):
            Rk=[r for r in res if r[0]==kind and r[1]>=h0 and r[2]<=h1]
            if not Rk: continue
            I=np.concatenate([r[3] for r in Rk]); p=np.concatenate([r[4] for r in Rk]); x=D.loc[I]; out=[]
            for nm,cy,cn,ok in (("assumed, before 17 Dec",q[I]+hs[I],1-q[I]+hs[I],(x.d<dt.date(2026,12,17)).values),("real offers since 18 Dec",a[I],1-b[I],real[I]&has[I].all(1))):
                for e in (.03,.05,.08,.12):
                    L=[]
                    for yes in (1,0):
                        c=cy if yes else cn; pr=p if yes else 1-p; g=(pr-c-fee(c)>=e)&(c>.02)&(c<.96)&ok[:,None]; i,j=np.where(g); L.append(pd.DataFrame(dict(ev=x.ev.values[i],mk=j,yes=yes,h=x.h.values[i],c=c[g],won=(x.w.values[i]==j)==bool(yes),d=x.d.values[i])))
                    L=pd.concat(L).sort_values("h").drop_duplicates(["ev","mk","yes"]); 
                    if len(L)<12: continue
                    L["e"]=L.won-L.c-fee(L.c); L["r"]=L.e/L.c; dd=L.groupby("d").r.sum(); out.append(f"  {nm}, edge {e}: {len(L)} bets, paid {L.c.mean():.2f}, {100*L.e.mean():+.1f}c, {100*L.r.mean():+.0f}% of the money (t {dd.mean()/dd.std()*len(dd)**.5:.1f}, days up {(dd>0).sum()}/{len(dd)})")
            if out: print(f"{kind} {h0}..{h1}:"); print("\n".join(out))

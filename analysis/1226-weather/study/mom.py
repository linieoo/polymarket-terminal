from base import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); CC=np.array([[ (a+b)/2 if a>-900 and b<900 else (b-1 if a<=-900 else a+1) for a,b,_ in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E])
P=pd.read_pickle("prices.pkl"); J=(P.ev.values.astype("int64")*16+P.mk.values)*(1<<34)+P.ts.values; pp=P.p.values
ev=np.array([e for e in meta.index if meta.kind[e]=="high" and dt.date(2026,10,20)<=meta.date[e]<=dt.date(2026,12,16)])   # finer steps than 30 minutes since about 20 October
def prices(ev,t):
    k=(ev[:,None]*16+np.arange(11)[None]).astype("int64")*(1<<34)+t[:,None].astype("int64"); i=np.searchsorted(J,k,side="right")-1; ok=(i>=0)&((J[np.maximum(i,0)]>>34)==(k>>34)); return np.where(ok,pp[np.maximum(i,0)],np.nan)
def mean(ev,t):
    q=prices(ev,t); s=q.sum(1); g=np.isfinite(s)&(s<1.2)&(s>.9); q=q**1.1; m=(q*CC[ev]).sum(1)/q.sum(1); return np.where(g,m/np.where(meta.unit[ev].values=="F",1.8,1),np.nan)
day=(meta.t0[ev].values//86400)*86400
def reg(a,b,c,nm):
    """does the move from a to b (UTC hours, day before the market's day) go on from b to c"""
    out=[]
    for dd in (-1,0):          # the UTC day before / the UTC day in which the local day starts
        t=day+dd*86400; m0,m1,m2=(mean(ev,(t+x*3600).astype("int64")) for x in (a,b,c)); h=(t+c*3600-meta.t0[ev].values)/3600; ok=np.isfinite(m0+m1+m2)&(h<=1); x=(m1-m0)[ok]; y=(m2-m1)[ok]
        if ok.sum()>100: be=(x*y).sum()/(x*x).sum(); se=np.sqrt(((y-be*x)**2).mean()/(x*x).sum()); big=np.abs(x)>.15; out.append((ok.sum(),be,se,big.sum(),100*(np.sign(x[big])*y[big]).mean()))
    print(nm," | ".join(f"n {n} goes on by {b:+.2f} (se {s:.2f}); after moves over 0.15: n {k}, further {q:+.1f} hundredths" for n,b,s,k,q in out))
for a,b,c in ((6.9,7.25,9),(6.9,7.5,9),(6.9,8,10),(6.9,8.5,12),(12.9,13.25,15),(12.9,13.5,15),(18.9,19.25,21),(18.9,19.5,21),(.9,1.25,3),(3,3.5,5),(4.5,5,6.5),(9.5,10,11.5),(10.5,11,12.5),(15.5,16,17.5),(16.5,17,18.5),(21,21.5,23)): reg(a,b,c,f"{int(a)}:{int(a%1*60):02d}-{int(b)}:{int(b%1*60):02d}-{int(c)}:{int(c%1*60):02d}")

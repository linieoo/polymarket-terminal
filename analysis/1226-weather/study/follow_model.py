"""18 to 26 December: do the winners' bets agree with one of the forecasts as it stood when they bought?"""
from liveintra import *
from cmpm import probs, E
meta=pd.read_pickle("meta.pkl").set_index("ev"); T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T=T[(T.date>=dt.date(2026,12,18))&(T.c>.04)&(T.c<.96)&(T.h<2)]
NM="gfs ecmwf icon gem jma".split()
def ext(s,date,k,tau,m):
    x=L.get((s,m)); 
    if not x: return None
    i=np.searchsorted([q[0] for q in x],tau,side="right")-1
    if i<0: return None
    ts,u0,h=x[i]; t=u0+3600*np.arange(len(h)); v=h+BT[s,m][(t//3600)%24]; a,b=local_day(s,date); z=v[(t>=a)&(t<b)]; 
    return None if len(z)<23 or np.isnan(z).any() else (z.max() if k=="high" else z.min())
lg=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)))
from scipy.optimize import minimize
for w in sys.argv[1:]:
    x=T[(T.wallet==w)&T.ev.map(lambda e:isinstance(meta.st[e],str) and (meta.st[e],1) in BT)]; out=[]
    if len(x)<40: print(w,"few",len(x)); continue
    Q={m:[] for m in range(1,6)}; keep=[]
    for r in x.itertuples():
        v=[ext(meta.st[r.ev],r.date,r.kind,r.ts,m) for m in range(1,6)]
        if any(q is None for q in v): keep.append(False); continue
        keep.append(True); sd=1.15 if r.kind=="high" else 1.3
        for m,q in zip(range(1,6),v): p=probs(np.array([q]),np.array([sd]),np.array([r.ev]))[0][r.mk]; Q[m].append(p if r.bet else 1-p)
        q=np.dot(v,W[1:])/W[1:].sum(); p=probs(np.array([q]),np.array([sd*.92]),np.array([r.ev]))[0][r.mk]; out.append(p if r.bet else 1-p)
    y=x[np.array(keep)]; o=np.array(out); c=y.c.values; print(w,"n",len(y),"events",y.ev.nunique(),"paid %.3f won %.3f"%(c.mean(),y.won.mean()),"| chance said by","  ".join(f"{NM[m-1]} {np.mean(Q[m]):.3f}" for m in Q),"mix %.3f"%o.mean(),"| edge when the mix agrees (> price) n %d %.1fc, else n %d %.1fc"%((o>c).sum(),100*(y.won.values-c)[o>c].mean(),(o<=c).sum(),100*(y.won.values-c)[o<=c].mean()))

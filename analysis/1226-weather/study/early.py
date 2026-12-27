"""what is an airport's reading worth N minutes before its report is made?  Ranges ruled out by a report: what was still bid for them; ranges that become the leader: what were they offered at?"""
from base import *
from scipy.stats import norm
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); B=pd.read_pickle("booksq.pkl"); M=pd.read_pickle("live_metar.pkl"); M=M[M.typ=="METAR"]
bk=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values; bb=B.bid.values; ba=B.ask.values
def book(ev,mk,t):
    i=np.searchsorted(bk,(ev*16+mk)*(1<<34)+int(t),side="right")-1
    return (0.,1.) if i<0 or bk[i]>>34!=ev*16+mk else (bb[i],ba[i])
G={s:g for s,g in M.groupby("st")}; out=[]; LAG=(60,45,30,20,15,10,5,2,0)
for ev,r in meta.iterrows():
    if r.date<dt.date(2026,12,18) or r.st not in G or r.w<0: continue
    e=E[ev]; g=G[r.st]; g=g[(g.t>=r.t0)&(g.t<r.t1)]
    if len(g)<4: continue
    ext=None; hi=r.kind=="high"
    for q in g.itertuples():
        v=float(value(q.v,r.unit)); old=ext; ext=v if ext is None else (max(ext,v) if hi else min(ext,v))
        if old is None or ext==old: continue
        for mk,(lo,h,_) in enumerate(e["b"]):
            was=(old<=h) if hi else (old>=lo); dead=(ext>h) if hi else (ext<lo)
            if was and dead: out.append((ev,mk,r.city,r.kind,(q.t-r.t0)/3600,q.t,old,ext,r.date,*[book(ev,mk,q.t-60*x)[0] for x in LAG],mk==r.w))
K=pd.DataFrame(out,columns=["ev","mk","city","kind","h","t","old","ext","date",*[f"b{x}" for x in LAG],"won"]); K.to_pickle("early.pkl"); d=K.date.nunique()
print(len(K),"ranges ruled out,",d,"days,",K.won.sum(),"won all the same")
K=K[~K.won]
for kd in ("high","lowe"):
    k=K[K.kind==kd]; print(kd,len(k),"a day %.0f"%(len(k)/d))
    for x in LAG:
        b=k[f"b{x}"]; g=b-.01*b*(1-b); ok=(b>=.03); sh=20/np.maximum(1-b,.02); print(f"  {x:3d} min before: mean bid {100*b.mean():.1f}c, with a bid of 3c or more: {ok.sum()/d:.0f} a day, their mean bid {100*b[ok].mean():.1f}c, $ a day at $20 each: {(g*sh)[ok].sum()/d:.0f}")

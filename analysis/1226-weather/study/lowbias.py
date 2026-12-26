from base import *
# lows: are warmer outcomes too cheap? by the bet's direction (warmer/colder than the favourite) and price; actual taker trades (kind of bet: Yes on a range; or No), equal weight per event and range
T=pd.read_pickle("trades.pkl"); T["e"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); P=np.load("panel.npz"); X=P["X"]; H=list(P["H"])
def fav(kind):
    x=T[(T.kind==kind)&(T.c>.03)&(T.c<.97)&(T.h>=-36)&(T.h<6)].copy(); hi=np.array([H.index(q) for q in (-36,-30,-27,-24,-21,-18,-15,-12,-9,-6,-3,0,2,4,5)]); hv=np.array([H[i] for i in hi]); k=hi[np.clip(np.searchsorted(hv,x.h.values,side="right")-1,0,len(hv)-1)]; p=X[x.ev.values,:,k]; s=p.sum(1); x["f"]=np.where(np.isfinite(s),np.nan_to_num(p).argmax(1),-1); x["pos"]=x.mk-x.f; return x[(x.f>=0)]
for kind in ("lowe","high"):
    x=fav(kind); x["half"]=np.where(x.date<dt.date(2026,11,14),0,1); print(kind,len(x))
    x["dir"]=np.where(x.bet==1,np.sign(x.pos),-np.sign(x.pos)).astype(int); x["what"]=np.where(x.bet==1,"Yes","No")
    for wh in ("Yes","No"):
        for lo,hi in ((.03,.1),(.1,.25),(.25,.5),(.5,.75),(.75,.97)):
            r=[]
            for d in (-1,0,1):
                g=x[(x.what==wh)&(x.c>=lo)&(x.c<hi)&(x.dir==d)]
                if len(g)<60: r.append(f"{'colder' if d<0 else 'warmer' if d else 'favourite'} ."); continue
                q=g.groupby(["ev","mk","half"]).e.mean().reset_index(); a=[100*q.e[q.half==i].mean() for i in (0,1)]; day=q.merge(g[["ev","date"]].drop_duplicates(),on="ev").groupby("date").e.mean(); r.append(f"{'colder' if d<0 else 'warmer' if d else 'favourite'} {100*q.e.mean():+.1f}c (t {day.mean()/day.std()*len(day)**.5:.1f}, halves {a[0]:+.1f}/{a[1]:+.1f}, n{len(q)})")
            print(f"  {wh} {lo:.2f}-{hi:.2f}: "+" | ".join(r))

"""when do prices learn of a report?  Ranges ruled out by a routine report: the moment after which nobody pays 5c for them any more, against the report's own time, airport by airport"""
from curve import *
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); T=pd.read_pickle("trades.pkl")[["ev","mk","ts","bet","c","size"]]; T=T[(T.c>0)&(T.c<1)]; T["y"]=np.where(T.bet==1,T.c,1-T.c); T=T.sort_values(["ev","mk","ts"],kind="stable"); K=(T.ev.values.astype("int64")*16+T.mk.values)*(1<<34)+T.ts.values.astype("int64"); Y=T.y.values; TS=T.ts.values
out=[]
for ev,r in meta.iterrows():
    if r.date<dt.date(2026,10,24) or r.st not in G or r.w<0: continue
    t,v=G[r.st]; i=(t>=r.t0)&(t<r.t1); t_,v_=t[i],v[i]; hi=r.kind=="high"; ext=None; prevt=None
    if len(t_)<16: continue
    for q,x in zip(t_,v_):
        z=float(value(int(round(x*10)),r.unit)); old=ext; ext=z if ext is None else (max(ext,z) if hi else min(ext,z)); pt=prevt; prevt=q
        if old is None or ext==old: continue
        for mk,(lo,h,_) in enumerate(E[ev]["b"]):
            if not (((old<=h) and (ext>h)) if hi else ((old>=lo) and (ext<lo))): continue
            a=np.searchsorted(K,(ev*16+mk)*(1<<34)+int(q)-5400); b=np.searchsorted(K,(ev*16+mk)*(1<<34)+int(q)+3600); y=Y[a:b]; s=TS[a:b]-q
            if len(y)<3: continue
            alive=np.where(y>=.05)[0]
            if not len(alive) or alive[-1]==len(y)-1: continue
            before=y[(s<-900)]; j=alive[-1]; out.append((ev,mk,r.st,r.kind,r.date,(q-r.t0)/3600,q,q-pt,before[-1] if len(before) else np.nan,s[j],s[j+1],y[j],mk==r.w))
R=pd.DataFrame(out,columns="ev mk st kind date h t gap before last_alive first_dead last_price won".split()); R.to_pickle("react.pkl"); R=R[~R.won]; print(len(R))
X=R[(R.before>=.08)]; print("ruled out ranges that cost 8c or more a quarter of an hour before:",len(X)); f=lambda g:" ".join(f"{x/60:+6.1f}" for x in np.percentile(g,[10,25,50,75,90]))
print("last buy at 5c or more, minutes after the report's own time (10 25 50 75 90 %)"); print("all",f(X.last_alive),"| first after it:",f(X.first_dead))
for s,g in sorted(X.groupby("st"),key=lambda x:np.median(x[1].last_alive)): print(f"{s} {len(g):4d} | last alive {f(g.last_alive)} | next trade {f(g.first_dead)}")

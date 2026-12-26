from follow import *
Z=pd.read_pickle("livez.pkl"); P=np.load("livep.npz")["P"]; ix={(a,int(round(b*2))):i for i,(a,b) in enumerate(zip(Z.ev,Z.h))}
X=T[(T.date>=dt.date(2026,12,18))&(T.c>.03)&(T.c<.97)&(T.cost>=2)].copy(); i=np.array([ix.get((e,int(np.floor(h*2))),-1) for e,h in zip(X.ev,X.h)]); X=X[i>=0]; i=i[i>=0]; p=P[i,X.mk.values]; X["pm"]=np.where(X.bet==1,p,1-p); X["g"]=X.pm-X.c
S=skill(T,dt.date(2026,10,1),dt.date(2026,12,17)); S.to_pickle("skill.pkl"); X["t"]=X.wallet.map(S.t).where(X.wallet.map(S.days)>=10); X["grp"]=pd.cut(X.t.fillna(-50),[-99,-49,-1,1,2.5,99],labels=["unknown","bad","middle","good","best"])
X.to_pickle("tape3.pkl")
def st(q): 
    if len(q)<30: return f"n {len(q)}"
    e=q.groupby("ev").edge.agg(["sum","size"]); m=q.edge.mean(); se=np.sqrt(((e["sum"]-m*e["size"])**2).sum())/len(q); return f"n {len(q):6d} ev {q.ev.nunique():3d} {100*m:+5.1f}c (se {100*se:.1f})"
for kd in ("high","lowe"):
    for a,b in ((-48,-24),(-24,-12),(-12,0),(0,6),(6,10),(10,14),(14,24)):
        x=X[(X.kind==kd)&(X.h>=a)&(X.h<b)]; print(f"\n{kd} {a}..{b}")
        for nm,q in (("all",x),("best",x[x.grp=="best"]),("good",x[x.grp=="good"]),("rest",x[~x.grp.isin(["best","good"])])): print(f"  {nm:5s}| we disagree by 10c+ {st(q[q.g<-.1])} | -10..0 {st(q[(q.g>=-.1)&(q.g<0)])} | 0..5 {st(q[(q.g>=0)&(q.g<.05)])} | 5..10 {st(q[(q.g>=.05)&(q.g<.1)])} | 10+ {st(q[q.g>=.1])}")

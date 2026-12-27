"""all 67 days with assumed offers: the middle of the price history plus half the usual spread (by kind, unit, price, hour), one buy a side the first time it is cheap enough.  greal.py gv_X.pkl [extra cents]"""
from gbook import *
from gtape import line
def bets(D,P,q,late=1,extra=0.,lo=.02,hi=.96):
    """late: rows (steps) between our view and the price paid; both must be cheap"""
    ok=np.isfinite(P).all(1)&np.isfinite(q).all(1); hs=half_spread(D,q); key=D.ev.values.astype("int64")*10000+D.q.values; j=np.searchsorted(key,key+late); j=np.minimum(j,len(D)-1); same=key[j]==key+late; w=D.w.values; out=[]
    for yes in (1,0):
        c0=(q if yes else 1-q)+hs+extra; c0=np.ceil(c0*100-1e-6)/100; c1=c0[j]; p=P if yes else 1-P; r,m=np.where((p-c0-fee(c0)>=.02)&(c1>lo)&(c1<hi)&(c0>lo)&ok[:,None]&same[:,None]&ok[j][:,None]); c=c1[r,m]; out.append(pd.DataFrame(dict(ev=D.ev.values[r],mk=m,bet=yes,c=c,p=p[r,m].astype(float),g=(p-c0-fee(c0))[r,m],won=((m==w[r])==bool(yes)).astype(float),row=r,h=D.h.values[r],kind=D.kind.values[r],date=D.d.values[r],since=D.since.values[r],age=D.age.values[r],st=D.st.values[r])))
    T=pd.concat(out,ignore_index=True); T=T[T.g-np.maximum(T.c-(T.p-T.g-fee(T.c)),0)>=.0]; T["e"]=T.won-T.c-fee(T.c); return T.sort_values("h",kind="stable")
if __name__=="__main__":
    D,PM,Q,q=build(ARG[1]); P,W=pooled(D,PM,Q); T=bets(D,P,q,1,float(ARG[2])/100 if len(ARG)>2 else 0.); T.to_pickle("greal_bets.pkl")
    for kind in ("high","lowe"):
        for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,9),(9,12),(12,15),(15,23)):
            g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)]
            for e in (.03,.06,.1):
                for nm,b in (("Yes",1),("No",0)): line(g[(g.bet==b)&(g.g>=e)].drop_duplicates(["ev","mk"]),f"{kind} {h0}..{h1} edge {e} {nm}")

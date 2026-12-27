"""the same on the recorded order books since 17 December: buy at the best offer the first time it is cheap enough, one buy a side.  gquote.py gv_X.pkl [seconds after our view]"""
from gbook import *
from gtape import line
import sim2
def bets(D,P,late=60,lo=.02,hi=.96):
    g=(D.d.values>=dt.date(2026,12,17))&np.isfinite(P).all(1); i=np.where(g)[0]; ev=D.ev.values[i]; b,a,has=sim2.quotes(ev,D.tau.values[i].astype("int64")+late); full=has.all(1); out=[]; w=D.w.values[i]
    for yes in (1,0):
        c=a if yes else 1-b; p=P[i] if yes else 1-P[i]; r,m=np.where((c>lo)&(c<hi)&full[:,None]); cc=c[r,m]; k=i[r]; out.append(pd.DataFrame(dict(ev=ev[r],mk=m,bet=yes,c=cc,p=p[r,m].astype(float),won=((m==w[r])==bool(yes)).astype(float),row=k,h=D.h.values[k],kind=D.kind.values[k],date=D.d.values[k],since=D.since.values[k],age=D.age.values[k])))
    T=pd.concat(out,ignore_index=True); T["e"]=T.won-T.c-fee(T.c); T["g"]=T.p-T.c-fee(T.c); return T.sort_values(["h"],kind="stable")
if __name__=="__main__":
    D,PM,Q,q=build(ARG[1]); P,W=pooled(D,PM,Q); T=bets(D,P,int(ARG[2]) if len(ARG)>2 else 60)
    for kind in ("high","lowe"):
        for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,9),(9,12),(12,15),(15,23)):
            g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)]
            for e in (.03,.06,.1):
                for nm,b in (("Yes",1),("No",0)): line(g[(g.bet==b)&(g.g>=e)].drop_duplicates(["ev","mk"]),f"{kind} {h0}..{h1} edge {e} {nm}")

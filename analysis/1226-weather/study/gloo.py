"""money on the recorded books with weights fitted on the other days of the same period.  gloo.py gv_X.pkl"""
from ginfo import *
from gtape import line
X,PM,Q,b,a=recorded(ARG[1],15); P,T=logloo(X,PM,Q); ev=X.ev.values; b2,a2,_=sim2.quotes(ev,X.tau.values.astype("int64")+60); w=X.w.values; out=[]
for yes in (1,0):
    c=a2 if yes else 1-b2; p=P if yes else 1-P; r,m=np.where((c>.02)&(c<.96)); out.append(pd.DataFrame(dict(ev=ev[r],mk=m,bet=yes,c=c[r,m],p=p[r,m],won=((m==w[r])==bool(yes)).astype(float),h=X.h.values[r],kind=X.kind.values[r],date=X.d.values[r],st=X.st.values[r],sp=(a2-b2)[r,m])))
T=pd.concat(out,ignore_index=True); T["e"]=T.won-T.c-fee(T.c); T["g"]=T.p-T.c-fee(T.c); T=T.sort_values("h",kind="stable"); T.to_pickle("gloo_bets.pkl")
for kind in ("high","lowe"):
    for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,9),(9,12),(12,15),(15,23)):
        g=T[(T.kind==kind)&(T.h>=h0)&(T.h<h1)]
        for e in (.03,.06,.1):
            for nm,bb in (("Yes",1),("No",0)): 
                x=g[(g.bet==bb)&(g.g>=e)].drop_duplicates(["ev","mk"])
                if len(x)>=15: line(x,f"{kind} {h0}..{h1} edge {e} {nm}")

"""is it the forecast, or is that side cheap anyway?  Mean result by how cheap we think it is, first look in each 3-hour block; assumed offers before 17 December and recorded books since"""
from gbook import *
import sim2
from g3bets import fair
D,PM,Q,q,P,W=fair("gv_ga.pkl","gv_go.pkl",3); w=D.w.values; full=np.abs(D.h.values-np.round(D.h.values))<1e-3; b,a,has=sim2.quotes(D.ev.values,D.tau.values.astype("int64")+60); new=(D.d.values>=dt.date(2026,12,17))&has.all(1); old=D.d.values<dt.date(2026,12,17); hs=half_spread(D,q); ok=np.isfinite(P).all(1)&full
for kind,h0,h1 in (("high",-36,-24),("high",-24,0),("high",0,8),("high",8,13),("lowe",-36,-24),("lowe",-24,0),("lowe",0,8),("lowe",8,13)):
    for nm,yes in (("Yes",1),("No",0)):
        s=f"{kind} {h0:3d}..{h1:3d} {nm:3s}"
        for t,g in (("old",old),("new",new)):
            i=np.where(ok&g&(D.kind==kind).values&(D.h.values>=h0)&(D.h.values<h1)&(D.h.values%3==0))[0]
            if t=="old": c=np.ceil(((q[i] if yes else 1-q[i])+hs[i])*100-1e-6)/100
            else: c=a[i] if yes else 1-b[i]
            p=P[i] if yes else 1-P[i]; r,m=np.where((c>.05)&(c<.95)); cc=c[r,m]; e=((m==w[i][r])==bool(yes))-cc-fee(cc); G=p[r,m]-cc-fee(cc); dd=D.d.values[i][r]; s+=f" | {t}:"
            for x,y in ((-1,-.06),(-.06,-.03),(-.03,0),(0,.03),(.03,.06),(.06,1)):
                k=(G>=x)&(G<y)
                if k.sum()<30: s+="       .       "; continue
                z=pd.Series(e[k]).groupby(dd[k]).sum(); s+=f" {100*e[k].mean():+5.1f}({z.sum()/np.sqrt((z**2).sum()):+4.1f},{k.sum()})"
        print(s)

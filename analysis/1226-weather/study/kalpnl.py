"""money on the recorded offers for any rule on the five-minute grid: fair = odds scale, w logit q + a new + c old; one buy per range and side, the first time it is cheap enough, held.
kalpnl.py kind w a c half [stations out] [hours h0,h1] [part new|old: old = middle prices of the history, offers assumed half the usual spread away] [extra cost]"""
import sys; A_=sys.argv; KIND=A_[1]; W_,A,C,HALF=map(float,A_[2:6]); OUT=A_[6] if len(A_)>6 else "-"; HR=[float(x) for x in (A_[7] if len(A_)>7 else "-14,13").split(",")]
PART_=A_[8] if len(A_)>8 else "new"; XC=float(A_[9]) if len(A_)>9 else 0.; LATE=int(A_[10]) if len(A_)>10 else 0; KSP=float(A_[11]) if len(A_)>11 else 9.
sys.argv=["x",KIND,PART_,OUT]
from kalmove import *
Z=np.load(f"kalgrid_{KIND}.npz"); b,a=Z["b"][k].astype(float),Z["a"][k].astype(float)
if PART_=="old":
    sys.argv=["x"]
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()): from dayeval import half_spread
    hs=half_spread(X,q)+XC; b,a=q-hs,q+hs
g=lo(P)-lo(q); U=usual(X,g,HALF); r=np.isfinite(U).all(1)&(X.ksp.values<=KSP)
def fair(w,x,c): return 1/(1+np.exp(-(w*lo(q)+x*(g-U)+c*U)))  # every range by itself: adding them up to 1 makes false bargains of stale offers
fee=lambda p:.01*p*(1-p)
if LATE:  # decided now, bought LATE five-minute steps later at whatever it costs then
    j=np.minimum(np.arange(len(X))+LATE,len(X)-1); same=X.ev.values[j]==X.ev.values; j=np.where(same,j,np.arange(len(X))); a2,b2=a[j],b[j]; r&=same
else: a2,b2=a,b
def bets(F,e0,h0,h1,cmin=.02,cmax=.95):
    out=[]; W=X.w.values.astype(int); h=X.h.values; sel=r&(h>=h0)&(h<h1)
    for yes in (1,0):
        c=a if yes else 1-b; p=F if yes else 1-F; e=p-c-fee(c); i,j=np.where(sel[:,None]&(c>=cmin)&(c<=cmax)&(e>=e0)); c=np.clip(a2 if yes else 1-b2,.005,.995); out.append(pd.DataFrame(dict(ev=X.ev.values[i],mk=j,side="Yes" if yes else "No",d=X.d.values[i],h=h[i],t=X.t.values[i],c=c[i,j],p=p[i,j],won=((W[i]==j)==bool(yes)).astype(float))))
    L=pd.concat(out).sort_values("t",kind="stable").drop_duplicates(["ev","mk","side"]); L["e"]=L.won-L.c-fee(L.c); return L
def line(x,nm):
    if len(x)<10: return
    z=x.groupby("d").e.sum(); se=np.sqrt((z**2).sum())/len(x); u=20*x.e/x.c; print(f"  {nm:22s} {len(x):4d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% $20 each {u.sum():+.0f}, days up {(z>0).sum()}/{len(z)} "+(" ".join(f"{k}: {100*y.e.mean():+.1f}c({len(y)})" for k,y in x.groupby(pd.cut(pd.to_datetime(x.d),pd.to_datetime(["2026-10-01","2026-11-10","2026-11-28","2026-12-17"]),right=False,labels=["to 9 Nov","to 27 Nov","to 16 Dec"]),observed=True)) if PART_=="old" else ""))
if __name__=="__main__":
    F=fair(W_,A,C); print(KIND,"weights",W_,A,C,"half-life",HALF,"without",OUT,"hours",HR,"|",X.ev.nunique(),"markets")
    for e0 in (.03,.04,.05,.07,.1):
        L=bets(F,e0,*HR)
        for s in ("Yes","No"): line(L[L.side==s],f"edge {e0}+ {s}")

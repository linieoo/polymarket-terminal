"""US highs: Kalshi's price, Google's news, or both?  Five-minute grid; one buy a side of a range, the first time it is cheap enough, held.
fair on the odds scale = market + S x (Kalshi - market) + G x (Google's newest run - its runs 3 to 8 hours before).  kalgoo.py [out|only] [h0,h1]"""
import sys; A_=sys.argv; WHERE=A_[1] if len(A_)>1 else "same"; HR=[float(x) for x in (A_[2] if len(A_)>2 else "-14,13").split(",")]; sys.argv=["x"]
import io,contextlib,warnings; warnings.filterwarnings("ignore")
with contextlib.redirect_stdout(io.StringIO()): from dayeval import *
from dayeval import half_spread
lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996)))
X=pd.read_pickle("kalgrid_high.pkl"); Z=np.load("kalgrid_high.npz"); P,q,b,a=(Z[k].astype(float) for k in "Pqba"); s=q.sum(1); O3=["KLGA","KORD","KDAL"]; k=np.isfinite(q).all(1)&(s>.75)&(s<1.5)&(X.st.isin(O3).values==(WHERE=="other")); X=X[k].reset_index(drop=True); P,q,b,a=P[k],q[k],b[k],a[k]
key=lambda e,t:np.asarray(e).astype("int64")*10**6+(np.asarray(t).astype("int64")-1790000000)//900
def views(f):
    D,PM,_,_=pd.read_pickle(f); i=pd.Series(np.arange(len(D)),index=key(D.ev,D.tau)); i=i[~i.index.duplicated()]; j=i.reindex(key(X.ev,X.t)).values; ok=np.isfinite(j); out=np.full((len(X),11),np.nan); out[ok]=PM[j[ok].astype(int)]; return out
N,O=views("gb_ga.pkl"),views("gb_go.pkl"); L=lambda p:np.log(np.clip(p,.004,.996)); news=L(N)-L(O); news-=(np.clip(N,0,1)*news).sum(1,keepdims=True)*0
rec=X.rec.values.astype(bool); hs=half_spread(X,q); b=np.where(rec[:,None],b,q-hs); a=np.where(rec[:,None],a,q+hs); fee=lambda p:.01*p*(1-p); g=lo(P)-lo(q); wide=X.ksp.values<=.2; W=X.w.values.astype(int); h=X.h.values
print(WHERE,X.ev.nunique(),"markets, Google known",np.isfinite(N).all(1).mean().round(3))
def bets(F,ok,e0,cmin=.02,cmax=.95):
    out=[]; sel=ok&(h>=HR[0])&(h<HR[1])&np.isfinite(F).all(1)
    for yes in (1,0):
        c=a if yes else 1-b; p=F if yes else 1-F; e=p-c-fee(c); i,j=np.where(sel[:,None]&(c>=cmin)&(c<=cmax)&(e>=e0)); out.append(pd.DataFrame(dict(ev=X.ev.values[i],mk=j,side="Yes" if yes else "No",d=X.d.values[i],rec=rec[i],h=h[i],t=X.t.values[i],c=c[i,j],p=p[i,j],won=((W[i]==j)==bool(yes)).astype(float))))
    B=pd.concat(out).sort_values("t",kind="stable").drop_duplicates(["ev","mk","side"]); B["e"]=B.won-B.c-fee(B.c); B["u"]=20*B.e/B.c; return B
def line(x):
    if len(x)<8: return f"{len(x):4d} bets"+" "*40
    z=x.groupby("d").u.sum(); return f"{len(x):4d} bets {100*x.e.mean():+5.1f}c {100*x.u.sum()/20/len(x):+4.0f}% ${x.u.sum():+6.0f} t {z.mean()/z.std()*len(z)**.5:+.1f} up {(z>0).mean():.0%}"
f=lambda s,G,c=1.:1/(1+np.exp(-(lo(q)+s*g+G*news)))
if __name__=="__main__":
    for e0 in (.04,.06,.08):
        for nm,s,G,ok in (("Kalshi alone (k1)",.5,0.,wide),("Google's news alone",0.,.35,np.ones(len(X),bool)),("both",.5,.35,wide),("both, Google half",.5,.2,wide),("both, Kalshi less",.35,.35,wide)):
            B=bets(f(s,G),ok,e0); print(f"edge {e0:.2f} {nm:20s} | old: {line(B[~B.rec])} | new: {line(B[B.rec])}")
        print()

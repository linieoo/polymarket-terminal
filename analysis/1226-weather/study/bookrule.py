"""no forecast at all: what the shape of the book (bids and offers of the eleven ranges) says about the winner, highs, recorded books 18-26 Dec; every fit without the scored day.
bookrule.py KIND [STEP MIN]"""
import sys; KIND=sys.argv[1]; STEP=int(sys.argv[2]) if len(sys.argv)>2 else 30; sys.argv=["x"]
from dayeval import *
I=meta[(meta.kind==KIND)&(meta.w>=0)&(meta.date>=dt.date(2026,12,18))&(meta.date<=dt.date(2026,12,26))&meta.st.notna()]
rows=[(e,r.date,r.st,r.t0,h,r.t0+h*3600,int(r.w)) for e,r in I.iterrows() for h in np.arange(-36,23,STEP/60)]; D=pd.DataFrame(rows,columns="ev d st a h tau w".split())
b,a,ok=sim2.quotes(D.ev.values,D.tau.values.astype("int64")); k=ok.all(1); D,b,a=D[k].reset_index(drop=True),np.nan_to_num(b[k]),a[k]; a=np.where(np.isfinite(a),a,1.); W=D.w.values; d=D.d.values; ds=np.unique(d); sb,sa=b.sum(1),a.sum(1)
n=lambda x:x/x.sum(1,keepdims=True) if False else x/x.sum(1,keepdims=True)
F=[np.log(n(b+.005)),np.log(n(np.maximum(a,.001)))]
def pr(x,m): z=sum(c*f[m] for c,f in zip(x,F)); z=z-z.max(1,keepdims=True); p=np.exp(z); return p/p.sum(1,keepdims=True)
CLS=[(-36,-24),(-24,-12),(-12,0),(0,4),(4,9),(9,12),(12,15),(15,19),(19,23)]
P=np.full(b.shape,np.nan); XS={}
for h0,h1 in CLS:
    g=((D.h>=h0)&(D.h<h1)).values; xs=[]
    for q in ds:
        tr=g&(d!=q); te=g&(d==q)
        if te.any() and tr.sum()>40: f=minimize(lambda x:-np.log(np.maximum(pr(x,tr)[np.arange(tr.sum()),W[tr]],1e-9)).mean()+.002*((x-np.array([.4,.7]))**2).sum(),[.4,.7],method="Nelder-Mead"); P[te]=pr(f.x,te); xs.append(f.x)
    XS[(h0,h1)]=np.mean(xs,0) if xs else None
def bets(e,h0,h1,lag=0,slip=0.,sides=(1,0),lo=.05,hi=.97,first=True):
    g0=((D.h>=h0)&(D.h<h1)).values; b1,a1,_=sim2.quotes(D.ev.values,(D.tau.values+lag).astype("int64")); b1=np.nan_to_num(b1); a1=np.where(np.isfinite(a1),a1,1.); L=[]
    for yes in sides:
        c=a if yes else 1-b; c1=(a1 if yes else 1-b1); p=P if yes else 1-P; g=(p-c-fee(c)>=e)&(c>lo)&(c<hi)&g0[:,None]&(c1<=c+.011); i,j=np.where(g); L.append(pd.DataFrame(dict(ev=D.ev.values[i],mk=j,yes=yes,h=D.h.values[i],c=c1[g]+slip,p=p[g],won=(W[i]==j)==bool(yes),d=d[i],st=D.st.values[i])))
    L=pd.concat(L).sort_values("h",kind="stable"); L=L.drop_duplicates(["ev","mk","yes"]) if first else L; L["e"]=L.won-L.c-fee(L.c); L["r"]=L.e/L.c; return L
def say(L):
    if len(L)<8: return f"{len(L):4d} bets"
    x=L.groupby("d").e.sum(); r=L.groupby("d").r.sum(); return f"{len(L):4d} bets, paid {L.c.mean():.2f} said {L.p.mean():.2f} won {L.won.mean():.2f}, {100*L.e.mean():+5.1f}c (t {x.mean()/x.std()*len(x)**.5:4.1f}) {100*L.r.mean():+4.0f}% (t {r.mean()/r.std()*len(r)**.5:4.1f}, {(r>0).sum()}/{len(r)})"
if __name__=="__main__":
    print(len(D),"looks"); 
    for c,x in XS.items():
        g=((D.h>=c[0])&(D.h<c[1])).values; r=np.arange(len(D)); ls=lambda p:-np.log(np.maximum(p[r[g],W[g]],1e-4)).mean(); print(c,"weights bids, offers",None if x is None else x.round(2),"score: middle %.3f, this %.3f"%(ls(n((a+b)/2)),ls(P)),"| sums",sb[g].mean().round(2),sa[g].mean().round(2))
        for e in (.02,.03,.05): print("    edge",e,"| at once",say(bets(e,*c)),"| 5 min late",say(bets(e,*c,lag=300)),"| Yes",say(bets(e,*c,lag=60,sides=(1,))),"| No",say(bets(e,*c,lag=60,sides=(0,))))

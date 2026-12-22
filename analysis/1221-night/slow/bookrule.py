"""The days-ahead rule on the night's recorded books (once a minute, every offer that was there): buy at the ask when it is m under the corrected price, sell into the bid.
bookrule.py '{"W":14400,"z":1,"m":0.02,"y":-0.01}' ..."""
import sys, json, pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from scipy.stats import norm as ND
BK=pickle.load(open("/home/user/audit/sb/books.pkl","rb"))
def corrected(A,r,W,z,lam=1.,least=6,wide=.08):
    t,S,f,b,bu,a,au,dl=A.T; mid=(a+b)/2; ok=np.isfinite(mid)&(a-b<=wide)&(b>0)&(f>0)&(f<1); cv=z and r["kind"]=="hit"; ff=np.clip(f,.0005,.9995); mm=np.clip(np.where(ok,mid,.5),.0005,.9995); g=np.where(ok,ND.ppf(ff)-ND.ppf(mm) if cv else ff-mm,0.); cs=np.r_[0,np.cumsum(g)]; cn=np.r_[0,np.cumsum(ok)]; i=np.arange(len(t)); lo=np.searchsorted(t,t-W); n=cn[i]-cn[lo]; u=np.where(n>=least,(cs[i]-cs[lo])/np.maximum(n,1),np.nan); fc=ND.cdf(ND.ppf(ff)-lam*u) if cv else ff-lam*u; return np.clip(fc,.001,.999)
def sim(o):
    R=[]; m,y=o.get("m",.02),o.get("y",-.01); q0,q1=o.get("q0",.1),o.get("q1",.95); usd=o.get("usd",20.); late=o.get("late",0); sp=o.get("spread",9.)
    for k,(r,A) in BK.items():
        if r["kind"] not in o.get("kinds",("above","between","hit")): continue
        t,S,f,b,bu,a,au,dl=A.T; H=(r["T"]-t)/3600; h0,h1=(3,72) if r["kind"]!="hit" else (.1,2000)
        if o.get("lam",1.)==0: fc=np.clip(f,.001,.999)
        else: fc=corrected(A,r,o.get("W",14400),o.get("z",1),o.get("lam",1.))
        hed=np.r_[0,np.cumsum(dl[:-1]*np.diff(np.log(S)))]; mid=(a+b)/2
        for yes in (1,0):
            ask,uask,bid,ubid,fv,sg=(a,au,b,bu,fc,1) if yes else (1-b,bu/np.maximum(b,1e-3)*(1-b),1-a,au/np.maximum(a,1e-3)*(1-a),1-fc,-1); fee=.01*ask*(1-ask); fb=.01*bid*(1-bid); e=fv-ask-fee; en=(e>=m)&(ask>=q0)&(ask<=q1)&(H>=h0)&(H<h1)&(ask-bid<=sp+1e-9); ex=bid-fb-fv>=y; sh=cost=hc=0.; opened=None
            if late: en&=np.r_[False,en[:-1]]
            for i in range(len(t)):
                if sh>1e-6 and ex[i] and bid[i]>0:
                    x=min(sh,ubid[i]/bid[i]); c=cost*x/sh; h=hc*x/sh; R.append((k,r["kind"],r["coin"],r["event"],t[i],0.,x*(bid[i]-fb[i])-c,x*(bid[i]-fb[i])-c-(sg*x*hed[i]-h),t[i]-opened,1)); sh-=x; cost-=c; hc-=h
                if en[i] and cost<usd-1:
                    u=min(usd-cost,uask[i]); x=u/ask[i]
                    if u<1 or x<5: continue
                    if sh<=1e-6: opened=t[i]
                    sh+=x; cost+=x*(ask[i]+fee[i]); hc+=sg*x*hed[i]; R.append((k,r["kind"],r["coin"],r["event"],t[i],u,0.,0.,0.,0))
            if sh>1e-6: mk=mid[-1] if np.isfinite(mid[-1]) else fc[-1]; mk=mk if yes else 1-mk; R.append((k,r["kind"],r["coin"],r["event"],t[-1],0.,sh*mk-cost,sh*mk-cost-(sg*sh*hed[-1]-hc),np.nan,2))
    return pd.DataFrame(R,columns=["m","kind","coin","ev","t","put","pl","free","held","what"])
def line(D):
    if not len(D) or D.put.sum()<1: return "-"
    e=D.groupby("ev").free.sum(); h=D.groupby(D.t//3600).pl.sum(); s=D[D.what==1]; return f"{(D.put>0).sum():4d} buys ${D.put.sum():6,.0f} | plain {D.pl.sum():+7.1f} = {100*D.pl.sum()/D.put.sum():+5.1f}% | no direction {D.free.sum():+7.1f} = {100*D.free.sum()/D.put.sum():+5.1f}% (t {e.sum()/max((e**2).sum()**.5,1e-9):+.1f}) | sold {len(s)}, after {s.held.median()/60:.0f} min | still held {D[D.what==2].free.sum():+.0f}"
if __name__=="__main__":
    for x in sys.argv[1:]:
        o=json.loads(x); D=sim(o); print(json.dumps(o)); print("   all  ",line(D))
        if not o.get("short"): [print(f"   {k:8s}{c}",line(g)) for (k,c),g in D.groupby(["kind","coin"])]

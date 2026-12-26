from base import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
B=pd.read_pickle("booksq.pkl"); bk=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values; bb=B.bid.values; ba=B.ask.values
def quotes(ev,t):
    """bid, ask of the 11 ranges at times t (vector) -> arrays n x 11"""
    k=(np.asarray(ev).astype("int64")[:,None]*16+np.arange(11)[None])*(1<<34)+np.asarray(t).astype("int64")[:,None]; i=np.searchsorted(bk,k,side="right")-1; ok=(i>=0)&((bk[np.maximum(i,0)]>>34)==(k>>34)); return np.where(ok,bb[np.maximum(i,0)],0.),np.where(ok,ba[np.maximum(i,0)],1.),ok
def offers(Z,P,lag=0):
    t=(Z.t0+Z.h*3600).values.astype("int64"); b,a,ok=quotes(Z.ev.values,t+lag); return b,a,ok
def buys(Z,P,bid,ask,edge,sel,wt=1.0,fee=.01,lo=.02,hi=.97,first=True,bid0=None,ask0=None,part=0.):
    """one buy per side of a range, the first time it is cheap enough"""
    mid=(bid+ask)/2; q=mid/np.maximum(mid.sum(1,keepdims=True),1e-9); p=wt*P+(1-wt)*q; out=[]
    w=Z.w.astype(int).values; ev=Z.ev.values; h=Z.h.values
    for yes in (1,0):
        c=ask if yes else 1-bid; pr=p if yes else 1-p; c0=c if bid0 is None else (ask0 if yes else 1-bid0); g=pr-c0-fee*c0*(1-c0); hit=(g>=np.maximum(edge,part*c0))&(c0>lo)&(c0<hi)&(c>lo)&(c<hi)&sel[:,None]&(c<=c0+.02); r,m=np.where(hit)
        out.append(pd.DataFrame(dict(ev=ev[r],mk=m,yes=yes,h=h[r],c=c[r,m],p=pr[r,m],won=((m==w[r])==bool(yes)).astype(int),date=Z.date.values[r],city=Z.city.values[r],kind=Z.kind.values[r])))
    R=pd.concat(out); R=R.sort_values(["ev","mk","yes","h"]); 
    if first: R=R.drop_duplicates(["ev","mk","yes"])
    R["pnl"]=R.won-R.c-fee*R.c*(1-R.c); return R
def show(R,nm):
    if len(R)<5: print(nm,"only",len(R)); return
    d=R.assign(r=R.pnl/R.c).groupby("date").r.sum(); print(f"{nm}: n {len(R)}, {R.ev.nunique()} markets, paid {R.c.mean():.2f}, said {R.p.mean():.2f}, won {R.won.mean():.2f}, {100*R.pnl.mean():+.1f}c a share (se {100*R.pnl.std()/np.sqrt(len(R)):.1f}), {100*(R.pnl/R.c).mean():+.1f}% of the money, by share-weight {100*R.pnl.sum()/R.c.sum():+.1f}%, days up {(d>0).sum()}/{len(d)}")
if __name__=="__main__":
    Z=pd.read_pickle("livez.pkl"); P=np.load("livep.npz")["P"]; ok=(Z.w>=0).values; b0,a0,has=offers(Z,P,0); b,a,_=offers(Z,P,300); full=has.all(1)&ok
    for kd in ("lowe","high"):
        for x,y in ((-36,-18),(-18,0),(0,5),(5,8),(8,12),(12,16),(16,22.5),(0,22.5),(8,22.5)):
            sel=full&(Z.kind==kd).values&(Z.h>=x).values&(Z.h<y).values
            for e in (.05,.1,.2): show(buys(Z,P,b,a,e,sel,bid0=b0,ask0=a0),f"{kd} {x}..{y} edge {e}")

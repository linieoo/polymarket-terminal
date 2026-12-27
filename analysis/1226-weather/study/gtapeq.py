"""the market's chances at any minute from the trades alone (for the days before the books were recorded), and bets against real later trades"""
from gearly import *
from newsreact import mids
T=pd.read_pickle("trades.pkl")[["ev","mk","ts","bet","c","size","buy"]]; T=T[(T.c>0)&(T.c<1)]
def side(b):
    g=T[T.bet==b]; k=(g.ev.values.astype("int64")*16+g.mk.values)*(1<<34)+g.ts.values.astype("int64"); o=np.argsort(k,kind="stable"); return k[o],g.c.values[o].astype(float)
KA,CA=side(1); KB,CB=side(0); CB=1-CB
def last(K,C,ev,t):
    k=(np.asarray(ev).astype("int64")[:,None]*16+np.arange(11)[None])*(1<<34)+np.asarray(t).astype("int64")[:,None]; i=np.searchsorted(K,k,side="right")-1; ok=(i>=0)&((K[np.maximum(i,0)]>>34)==(k>>34)); j=np.maximum(i,0); return np.where(ok,C[j],np.nan),np.where(ok,k-K[j],1e9)
def market(ev,t,hs=.012):
    """middles of the 11 ranges: last buy of Yes (an offer) and last buy of No (a bid), the fresher one counts more; the price series where nobody traded for three hours"""
    a,ta=last(KA,CA,ev,t); b,tb=last(KB,CB,ev,t); old=3*3600; a=np.where(ta<old,a-hs,np.nan); b=np.where(tb<old,b+hs,np.nan); wa=np.where(np.isfinite(a),1/(120+np.minimum(ta,1e8)),0); wb=np.where(np.isfinite(b),1/(120+np.minimum(tb,1e8)),0); s=wa+wb; m=np.where(s>0,(np.nan_to_num(a)*wa+np.nan_to_num(b)*wb)/np.maximum(s,1e-12),np.nan); p=mids(np.asarray(ev),np.asarray(t)); m=np.where(np.isfinite(m),np.clip(m,.001,.999),p)
    a,b=last(KA,CA,ev,t)[0]-hs,last(KB,CB,ev,t)[0]+hs; o=np.where(ta<=tb,a,b); o=np.where(np.isfinite(o),o,np.where(np.isfinite(a),a,b)); m=np.where(np.isfinite(m),m,np.clip(np.where(np.isfinite(o),o,.003),.001,.999)); return m,np.minimum(ta,tb)      # nobody traded for hours: the last trade, however old; never traded: next to nothing
if __name__=="__main__":
    D0,P0=rows("ge_480.pkl"); g=np.where((D0.kind=="high")&(D0.h>=8)&(D0.h<20)&(D0.d>=dt.date(2026,12,18)))[0][::7]; b,a,has=sim2.quotes(D0.ev.values[g],D0.tau.values[g].astype("int64")); m,age=market(D0.ev.values[g],D0.tau.values[g].astype("int64")); q=(a+b)/2; ok=has.all(1)&np.isfinite(m).all(1); x=(q>.05)&(q<.95)&ok[:,None]; print("ranges between 5 and 95c: trades' middle against the recorded one: mean difference %.4f, mean abs %.4f, age of the last trade median %.0f min, 90 %% %.0f"%((m-q)[x].mean(),np.abs(m-q)[x].mean(),np.median(age[x])/60,np.percentile(age[x],90)/60)); w=D0.w.values[g][ok]; r=np.arange(ok.sum()); n=lambda z:z/z.sum(1,keepdims=True); print("log score: books %.4f trades %.4f price series %.4f"%tuple(-np.log(np.maximum(n(z[ok])[r,w],1e-4)).mean() for z in (q,m,np.nan_to_num(mids(D0.ev.values[g],D0.tau.values[g].astype("int64"))))))

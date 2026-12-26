from base import *
T=pd.read_pickle("trades.pkl"); T=T[(T.date>=dt.date(2026,12,18))&(T.kind=="high")]; B=pd.read_pickle("booksq.pkl"); meta=pd.read_pickle("meta.pkl").set_index("ev")
print(B.head(3).to_string(), len(B)); bk=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values; bid,ask=B.bid.values,B.ask.values
k=(T.ev.values.astype("int64")*16+T.mk.values)*(1<<34)+T.ts.values
for lag in (-600,-240,-120,0,120,240,600):
    i=np.searchsorted(bk,k+lag,side="right")-1; ok=(i>=0)&((bk[np.maximum(i,0)]>>34)==(k>>34)); i=i[ok]; x=T[ok]; age=(k+lag)[ok]-bk[i]; g=age<300; b,a=bid[i],ask[i]
    # a taker buying Yes pays the ask of Yes; buying No = hitting the bid of Yes; in terms of the Yes price
    py=np.where(x.bet==1,x.c,1-x.c); ref=np.where(x.bet==1,a,b); e=(py-ref)[g&(x.c.values>.1)&(x.c.values<.9)]; print("lag",lag,"n",np.isfinite(e).sum(),"mean |trade - quote| %.2fc, median %.2fc, bias %.2fc"%(100*np.nanmean(np.abs(e)),100*np.nanmedian(np.abs(e)),100*np.nanmean(e)))
# winners against the last books of the day
bad=0; n=0
for ev in np.unique(T.ev):
    m=meta.loc[ev]; 
    if not np.isfinite(m.w): continue
    q=(int(ev)*16+np.arange(11)).astype("int64")*(1<<34)+int(m.t1)-1800; i=np.searchsorted(bk,q,side="right")-1; ok=(bk[np.maximum(i,0)]>>34)==(q>>34); bb=np.where(ok,np.nan_to_num(bid[i]),0); 
    if bb.max()>.8: n+=1; bad+=int(bb.argmax()!=int(m.w))
print("events whose last book shows a clear winner",n,"different from the official one",bad)

from base import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
E=events(); meta=pd.read_pickle("meta.pkl").set_index("ev"); B=pd.read_pickle("booksq.pkl")
H=np.array([-36,-30,-24,-18,-12,-6,0,3,6,8,10,12,13,14,15,16]); bk=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values
rows=[]
ne=len(E); QB=np.full((ne,11,len(H)),np.nan,"float32"); QA=QB.copy()
for ev in B.ev.unique():
    t0=meta.t0.get(ev); 
    if t0 is None: continue
    for m in range(11):
        q=(int(ev)*16+m)*(1<<34)+(t0+(H*3600)).astype("int64"); i=np.searchsorted(bk,q,side="right")-1; ok=(i>=0)&((bk[np.maximum(i,0)]>>34)==int(ev)*16+m)&(q<=(int(ev)*16+m)*(1<<34)+B.t.values[-1]); QB[ev,m,ok]=B.bid.values[i[ok]]; QA[ev,m,ok]=B.ask.values[i[ok]]
np.savez_compressed("quotes.npz",QB=QB,QA=QA,H=H)
mid=(QB+QA)/2; sp=QA-QB; hi=(meta.kind.reindex(range(ne))=="high").values; F=(meta.unit.reindex(range(ne))=="F").values
b=[0,.02,.05,.1,.2,.35,.5,.65,.8,.9,.96,1]
for nm,I in (("highest C",hi&~F),("highest F",hi&F),("lowest C",~hi&~F),("lowest F",~hi&F)):
    r=[]
    for k,h in enumerate(H):
        x=mid[I,:,k].ravel(); s=sp[I,:,k].ravel(); g=pd.Series(s).groupby(pd.cut(x,b)).median(); g.name=h; r.append(g*100)
    print("\n",nm,"median spread in cents by middle price and hour"); print(pd.concat(r,axis=1).round(1).to_string()); 
    k=list(H).index(-12); full=np.isfinite(mid[I,:,k]).sum(1)==11; print("sum of asks / of bids at -12h, median:",np.median(QA[I][full][:,:,k].sum(1)).round(3),np.median(QB[I][full][:,:,k].sum(1)).round(3),"events",full.sum())

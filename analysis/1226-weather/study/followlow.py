from base import *
# copying in the markets for the lowest temperature, on real offers 18-26 December: the first look after the buy whose volume has grown
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); B=pd.read_pickle("booksq.pkl"); bk=(B.ev.values.astype("int64")*16+B.mk.values)*(1<<34)+B.t.values; bid,ask,vol,bt=B.bid.values,B.ask.values,B.vol.values,B.t.values
fee=lambda c:.01*c*(1-c); T["e"]=(T.won-T.c-fee(T.c)).astype(float); T["usd"]=(T.c*T["size"]).astype(float)
def copies(w,kind,top=.05,maxage=420,h=(-60,30)):
    x=T[(T.wallet==w)&(T.kind==kind)&(T.c>.03)&(T.c<.95)&(T.h>=h[0])&(T.h<h[1])&(T.ts>=B.t.min())].sort_values("ts"); x=x[x.groupby(["ev","mk","bet"]).ts.diff().fillna(1e9)>3600]; out=[]
    for r in x.itertuples():
        k=(int(r.ev)*16+int(r.mk))*(1<<34)+int(r.ts); i=np.searchsorted(bk,k,side="right")-1
        if i<0 or (bk[i]>>34)!=(k>>34) or r.ts-bt[i]>600: continue
        j=i+1
        while j<len(bk) and (bk[j]>>34)==(k>>34) and bt[j]-r.ts<=maxage and vol[j]<=vol[i]: j+=1
        if j>=len(bk) or (bk[j]>>34)!=(k>>34) or bt[j]-r.ts>maxage: continue
        c0=ask[i] if r.bet else 1-bid[i]; c1=ask[j] if r.bet else 1-bid[j]; out.append((r.ev,r.mk,r.bet,r.date,float(r.c),float(c0),float(c1),int(r.won),bt[j]-r.ts,float(r.c*r.size)))
    return pd.DataFrame(out,columns="ev mk bet date c before after won wait usd".split())
if __name__=="__main__":
    P=pd.read_pickle("pos.pkl"); 
    # wallets good in the lows before 18 December
    L=T[(T.kind=="lowe")&(T.c>.03)&(T.c<.95)&(T.date<dt.date(2026,12,18))]; L=L.assign(r=L.e/L.c*np.minimum(L.usd,100)); g=L.groupby(["wallet","date"]).r.sum().reset_index().groupby("wallet").r.agg(["sum","mean","std","size"]); g["t"]=g["mean"]/g["std"]*np.sqrt(g["size"]); n=L.groupby("wallet").size(); g["n"]=n; good=g[(g["size"]>=12)&(g.t>2)].sort_values("t",ascending=False); print("good in the lows before 18 December:",len(good)); allc=[]
    for w in good.index[:40]:
        q=copies(w,"lowe"); 
        if len(q)<5: continue
        q["e"]=q.won-q.after-fee(q.after); q["w"]=w; allc.append(q); near=q[q.after<=q.c+.03]
        print(f"{w} t {good.t[w]:.1f} n {int(good.n[w])}: seen {len(q)}, paid {q.c.mean():.2f}, his result {100*(q.won-q.c).mean():+.1f}c, offer after {q.after.mean():.2f} (wait {q.wait.median():.0f} s) -> copy {100*q.e.mean():+.1f}c (se {100*q.e.std()/len(q)**.5:.1f}); only up to +3c: n {len(near)} {100*near.e.mean() if len(near) else 0:+.1f}c")
    a=pd.concat(allc).sort_values("wait").drop_duplicates(["ev","mk","bet"]); 
    for top in (.0,.01,.03,.05,.1,1): 
        q=a[a.after<=a.c+top]; d=q.groupby("date").e.sum(); print(f"all, offer up to +{100*top:.0f}c: n {len(q)}, pay {q.after.mean():.2f}, {100*q.e.mean():+.1f}c (se {100*q.e.std()/len(q)**.5:.1f}), {100*(q.e.sum()/q.after.sum()):+.1f}% of the money, days up {(d>0).sum()}/{len(d)}")

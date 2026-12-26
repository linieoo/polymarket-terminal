from follow import *
a0,a1=dt.date(2026,10,31),dt.date(2026,12,17); S=skill(T,a0,a1); good=set(S[(S.days>=10)&(S.t>=3)&(S.roi>=8)].index); print(len(good),"wallets"); 
X=T[(T.date>=dt.date(2026,12,18))&(T.c>.03)&(T.c<.97)].copy(); X["k"]=X.ev.astype("int64")*32+X.mk*2+X.bet; X=X.sort_values(["k","ts"],kind="stable").reset_index(drop=True); K=X.k.values*(1<<34)+X.ts.values; iS=X.wallet.isin(good).values&(X.cost.values>=2)
X_k=X.k.values; lead=np.where(iS)[0]; W=X.wallet.values; C=X.c.values; TS=X.ts.values; print(len(lead),"trades of theirs, own edge %.1fc"%(100*(X.won.values[lead]-C[lead]).mean()))
b=[0,1,3,6,10,20,40,60,120,300,900,1800,3600]
for lo,hi in zip(b[:-1],b[1:]):
    d=[];e=[];own=[]
    for i in lead:
        j=i+1
        while j<len(X) and X_k[j]==X_k[i] and TS[j]-TS[i]<=hi:
            if TS[j]-TS[i]>lo and W[j] not in good: d.append(C[j]-C[i]); e.append(X.won.values[j]-C[j]); own.append(X.won.values[i]-C[i]); break
            j+=1
    print(f"{lo:5d}..{hi:5d} s later: {len(d)} cases, price {100*np.mean(d):+.1f}c (median {100*np.median(d):+.1f}) against theirs, edge at it {100*np.mean(e):+.1f}c (se {100*np.std(e)/len(e)**.5:.1f}); theirs in the same cases {100*np.mean(own):+.1f}c")
# honest quote: the first look whose volume has grown since the trade
B=pd.read_pickle("booksq.pkl"); B["dv"]=B.groupby(["ev","mk"]).vol.diff().fillna(0); V=B[B.dv>0]; vk=(V.ev.values.astype("int64")*16+V.mk.values)*(1<<34)+V.t.values; vb=V.bid.values; va=V.ask.values; vt=V.t.values
x=X[iS].drop_duplicates(["ev","mk","bet"]); q=(x.ev.values.astype("int64")*16+x.mk.values)*(1<<34)+x.ts.values+3; i=np.searchsorted(vk,q); ok=(i<len(vk)); ok[ok]&=((vk[i[ok]]>>34)==(q[ok]>>34)); x=x[ok]; i=i[ok]; y=x.bet.values==1; px=np.where(y,va[i],1-vb[i]); late=vt[i]-x.ts.values; x=x.assign(px=px,late=late); x=x[(x.late<600)&(x.px>.02)&(x.px<.97)]; x["pnl"]=x.won-x.px-.01*x.px*(1-x.px)
print("\nfirst look that contains their trade: median",np.median(x.late),"s later; n",len(x)); 
for o in (0.0,.01,.02,.05,1): z=x[x.px<=x.c+o+1e-6]; print(f"  offered at most {o:.2f} above their price: n {len(z)}, paid {z.px.mean():.2f}, {100*z.pnl.mean():+.1f}c (se {100*z.pnl.std()/len(z)**.5:.1f}), {100*(z.pnl/z.px).mean():+.1f}% each | theirs {100*(z.won-z.c).mean():+.1f}c | low: n {(z.kind=='lowe').sum()} {100*z[z.kind=='lowe'].pnl.mean():+.1f}c, high {100*z[z.kind=='high'].pnl.mean():+.1f}c")

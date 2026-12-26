from base import *
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); T=T.sort_values("ts",kind="stable").reset_index(drop=True); T["cost"]=T.c*T["size"]
P=pd.read_pickle("prices.pkl"); pk=P.ev.values.astype("int64")*16+P.mk.values; pt=P.ts.values; pp=P.p.values
# joint key for searchsorted: key*2^34+ts
J=pk*(1<<34)+pt
def mid(ev,mk,t):
    q=(ev.astype("int64")*16+mk)*(1<<34)+t; i=np.searchsorted(J,q,side="right")-1; ok=(i>=0)&(pk[np.maximum(i,0)]==ev.astype("int64")*16+mk); r=np.where(ok,pp[np.maximum(i,0)],np.nan); return r
# next trade by somebody else, same range and same side of the bet, d1..d2 seconds later
g=T.assign(k=T.ev.astype("int64")*32+T.mk.astype("int64")*2+T.bet); g=g.sort_values(["k","ts"],kind="stable").reset_index(drop=True); K=g.k.values*(1<<34)+g.ts.values
def after(w,d1,d2):
    x=g[g.wallet==w]; q=x.k.values*(1<<34)+x.ts.values; a=np.searchsorted(K,q+d1); b=np.searchsorted(K,q+d2); out=np.full(len(x),np.nan)
    W=g.wallet.values; C=g.c.values
    for i,(p,r) in enumerate(zip(a,b)):
        for j in range(p,min(r,p+200)):
            if W[j]!=w: out[i]=C[j]; break
    return x,out
for w in "93dd5294fb eb1b3ef272 65f7226a82 0a0c42f6b1 6cd2a3a016 501c9ecce9 001cb0a0b0 3137eff3f4 38a1b79cc3 0172d9aea5 496f76bd5c 7cb284668a 72da12d9e5 21ec2ba8b1 3b22f9851d 6cc3b9f425 d1156233fc 8e40e10d9b a3f0b63cc3 686880eea8 c52465661b f0578c2218 2ef2f13f30".split():
    x=T[T.wallet==w]; own=(x.won-x.c); r=[w,len(x),x.date.max(),100*x.c.mean(),100*own.mean(),100*(own*x.cost/x.c).sum()/x.cost.sum()]
    for d in (0,300,900,3600):
        m=mid(x.ev.values,x.mk.values,x.ts.values+d); m=np.where(x.bet==1,m,1-m); ok=np.isfinite(m)&(m>.005)&(m<.995); r+= [100*(m[ok]-x.c.values[ok]).mean(),100*(x.won.values[ok]-m[ok]).mean()]
    y,o=after(w,20,1800); ok=np.isfinite(o); r+=[ok.sum(),100*(o[ok]-y.c.values[ok]).mean(),100*(y.won.values[ok]-o[ok]).mean()]
    print(" ".join(f"{v:.1f}" if isinstance(v,(float,np.floating)) else str(v) for v in r))
print("columns: wallet, trades, last day, own price, own edge c, own edge % of money | mid now-price, edge at mid now | mid +5min.. | +15 | +60 | n with a later trade of others within 30 min, its price - his, edge at it")

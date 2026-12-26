from base import *
# where does the price go after the best wallets' buys: at once, within hours, or only with the result?
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str); P=pd.read_pickle("prices.pkl"); J=(P.ev.values.astype("int64")*16+P.mk.values)*(1<<34)+P.ts.values; pp=P.p.values
def price(ev,mk,t):
    k=(ev.astype("int64")*16+mk)*(1<<34)+t; i=np.searchsorted(J,k,side="right")-1; ok=(i>=0)&((J[np.maximum(i,0)]>>34)==(k>>34)); return np.where(ok,pp[np.maximum(i,0)],np.nan), np.where(ok,t-(J[np.maximum(i,0)]&((1<<34)-1)),1e9)
W=sys.argv[1:] or "6cd2a3a016 93dd5294fb a3f0b63cc3 0a0c42f6b1 eb1b3ef272 65f7226a82 501c9ecce9 3137eff3f4 fa80052a88 d1156233fc 7cb284668a ce0b1054a2".split()
for w in W:
    x=T[(T.wallet==w)&(T.c>.03)&(T.c<.97)&(T.date>=dt.date(2026,10,24))]; e,m,t,b=x.ev.values,x.mk.values,x.ts.values.astype("int64"),x.bet.values; end=x.t1.values if "t1" in x else None
    out=[]; stop=np.minimum(x.t0.values+20*3600, 10**12)
    for nm,d in (("5 min before",-300),("5 min",300),("15 min",900),("1 h",3600),("3 h",10800),("6 h",21600),("12 h",43200),("24 h",86400)):
        q,age=price(e,m,t+d); v=np.where(b==1,q,1-q)-x.c.values; lim=np.array([(d-dt.date(1970,1,1)).days*86400+12*3600 for d in x.date])   # the series ends with the result an hour after 12:00 UTC
        g=np.isfinite(v)&(age<7200)&(t+d<lim); out.append(f"{nm} {100*np.mean(v[g]):+.1f} (n{g.sum()})" if g.sum()>30 else f"{nm} .")
    print(w,"n",len(x),"median hour %.0f"%x.h.median(),"paid %.0fc"%(100*x.c.mean()),"| "+", ".join(out),"| result %+.1f"%(100*(x.won-x.c).mean()))

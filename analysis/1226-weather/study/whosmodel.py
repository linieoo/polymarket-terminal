"""whose forecast do the winners follow? direction of their buys (range bought less the market's mean) on every model's day extreme less the market's mean, 27 November to 16 December"""
from newsreact import *
D=pd.read_pickle("wn3day.pkl"); names=["wn3","gfs_seamless","ecmwf_ifs025","icon_seamless","gem_seamless","jma_seamless"]; key={(s,d):i for i,(s,d) in enumerate(zip(D.st,D.d))}
T=pd.read_pickle("trades.pkl"); T["wallet"]=T.wallet.astype(str)
for w in sys.argv[1:]:
    x=T[(T.wallet==w)&(T.date>=dt.date(2026,11,27))&(T.date<=dt.date(2026,12,16))].copy(); x["st"]=x.city.map(CITY); x["i"]=[key.get((s,d),-1) for s,d in zip(x.st,x.date)]; x=x[x.i>=0]; x=x.sort_values("ts").drop_duplicates(["ev","mk","bet"])
    m=mean(x.ev.values,x.ts.values.astype("int64")-120); f=np.where(F[x.ev.values],1.8,1); cc=CC[x.ev.values,x.mk.values.astype(int)]/f; m0=m-np.where(F[x.ev.values],32/1.8,0); cc=cc-np.where(F[x.ev.values],32/1.8,0); y=(cc-m0)*np.where(x.bet==1,1,-1); hi=(x.kind=="high").values; M=np.stack([np.where(hi,D[f"mx_{n}"].values[x.i],D[f"mn_{n}"].values[x.i]) for n in names],1)-m0[:,None]; tr=np.where(hi,D.mx.values[x.i],D.mn.values[x.i])-m0
    ok=np.isfinite(M).all(1)&np.isfinite(y)&(np.abs(M)<8).all(1)
    if ok.sum()<40: print(w,"few",ok.sum()); continue
    c=[np.corrcoef(np.sign(y[ok]),M[ok,i])[0,1] for i in range(len(names))]; Z=np.column_stack([M[ok],tr[ok],np.ones(ok.sum())]); b,*_=np.linalg.lstsq(Z,np.sign(y[ok]),rcond=None); r=np.sign(y[ok])-Z@b; se=np.sqrt(np.diag(np.linalg.inv(Z.T@Z))*r.var()); ag=[(np.sign(M[ok,i])==np.sign(y[ok])).mean() for i in range(len(names))]
    print(f"{w}: {ok.sum()} buys | buys on the side of each model: "+", ".join(f"{n.split('_')[0]} {100*a:.0f}%" for n,a in zip(names,ag))+f" | of the truth {100*(np.sign(tr[ok])==np.sign(y[ok])).mean():.0f}% | all together: "+", ".join(f"{n.split('_')[0]} {v:+.2f} (t {v/s:.1f})" for n,v,s in zip(names+["TRUTH"],b,se)))

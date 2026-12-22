"""12 hours to a week before noon: fair price from (a) our volatilities, (b) Binance's option index alone, (c) both; against the market's price. Fitted before 1 November, tested on trades of Nov-Dec"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import mid4, slowlib; from scipy.stats import t as TD; from scipy.optimize import minimize
HS=[270,400,600,760,1000,1440,2000,2880,4320,6500,10080]; B=pd.read_pickle("Bweek.pkl"); M=slowlib.markets(); o=[]
def fit_t(y):
    r=minimize(lambda p:-np.mean(TD.logpdf(y*np.exp(p[0]),np.exp(p[1]))+p[0]),[.1,1.8],method="Nelder-Mead"); return r.x
for coin,C in (("btc","BTC"),("eth","ETH")):
    Q=mid4.lead(coin); F=Q.F; V=np.load(f"/home/user/audit/bvol/{C}.npy"); V=V[V[:,1]>5]; n=len(F.lp); T0=int(F.ts[0])+60*np.arange(n); k=np.maximum(np.searchsorted(V[:,0],T0,side="right")-1,0); liv=2*np.log(V[k,1]/100); liv[T0<V[0,0]]=np.nan; r2=np.r_[0,np.cumsum(np.diff(F.lp)**2)]; c=F.cut
    T=B[(B.coin==coin)&(B.left>=300)].copy(); m=M.reindex(T.market); lo,hi=m.lo.values.astype(float),m.hi.values.astype(float); ii=np.minimum(F.idx(T.ts.values.astype(float)),len(Q.L)-1); h=np.clip(T.left.values,1,10079); lh=np.log(h); S=T.S.values
    for nm in ("own","index","both"):
        lv=np.zeros((len(HS),len(T))); par=[]
        for j,H in enumerate(HS):
            i=np.arange(43300,c-H,7); i=i[np.isfinite(liv[i])]; sv=F.cse[i+H]-F.cse[i]; rv=np.log((r2[i+H]-r2[i])/sv+Q.eps); X=lambda q:{"own":np.c_[np.ones(len(q)),Q.L[q]],"index":np.c_[np.ones(len(q)),liv[q]],"both":np.c_[np.ones(len(q)),Q.L[q],liv[q]]}[nm]
            A=X(i); b=np.linalg.lstsq(A,rv,rcond=None)[0]; y=F.lp[i+H]-F.lp[i]; b[0]+=np.log(np.mean(y**2/sv/np.exp(A@b))); par.append(fit_t(y/np.sqrt(sv*np.exp(A@b)))); lv[j]=X(ii)@b
        q=np.interp(lh,np.log(HS),np.arange(len(HS))); a=np.floor(q).astype(int); w=q-a; e=np.minimum(a+1,len(HS)-1); r=np.arange(len(T)); LV=lv[a,r]*(1-w)+lv[e,r]*w; end=np.minimum(ii+np.ceil(h).astype(int),len(F.cse)-1); sd=np.sqrt(np.exp(LV)*(F.cse[end]-F.cse[ii])); P=np.array(par); sc=np.exp(np.interp(lh,np.log(HS),P[:,0])); nu=np.exp(np.interp(lh,np.log(HS),P[:,1]))
        up=lambda K:TD.sf(np.log(np.maximum(K,1e-9)/S)/sd*sc,nu); p=np.where(lo>0,up(lo),1.)-np.where(np.isfinite(hi),up(np.where(np.isfinite(hi),hi,1.)),0.); T["f_"+nm]=np.where(T.yes.astype(bool),p,1-p); T["sd_"+nm]=sd/np.sqrt(h/525600)
    o.append(T)
D=pd.concat(o); D.to_pickle("Bweekiv.pkl"); lg=lambda p,w:-np.mean(np.where(w>0,np.log(np.clip(p,1e-3,1)),np.log(np.clip(1-p,1e-3,1))))
for coin in ("btc","eth"):
    for a,b in ((360,720),(720,1080),(1080,1440),(1440,2160),(2160,2880),(2880,5760),(5760,10080)):
        g=D[(D.coin==coin)&(D.left>=a)&(D.left<b)]; g=g.assign(b=g.left//60).sample(frac=1,random_state=2).drop_duplicates(["market","b"]); print(f"{coin} {a//60}-{b//60} h: price {lg(g.q,g.won):.4f} | own {lg(g.f_own,g.won):.4f} index {lg(g.f_index,g.won):.4f} both {lg(g.f_both,g.won):.4f} | half with price: own {lg((g.f_own+g.q)/2,g.won):.4f} index {lg((g.f_index+g.q)/2,g.won):.4f} both {lg((g.f_both+g.q)/2,g.won):.4f} n {len(g)} | yearly vol own {g.sd_own.mean():.2f} index {g.sd_index.mean():.2f}",flush=True)

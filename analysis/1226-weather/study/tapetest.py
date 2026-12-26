from base import *
from scipy.stats import t as tdist
pd.set_option("display.width",260); pd.set_option("display.max_columns",40)
E=events(); meta=pd.read_pickle("meta.pkl"); X=pd.read_pickle("intrap.pkl"); 
LO=np.array([[b[0] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float); HI=np.array([[b[1] for b in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E],float)
def chances(X,meta):
    """P[event row x range] for every (event, hour)"""
    m=meta[meta.w>=0]; m=m[np.isfinite(LO[m.ev]).all(1)]; Y=m.merge(X,left_on=["st","date"],right_on=["st","d"]); F=(Y.unit=="F").values; hi=(Y.kind=="high").values
    mu=np.where(hi,Y.mu_high,Y.mu_lowe); sg=np.where(hi,Y.sg_high,Y.sg_lowe); ok=np.isfinite(mu); Y=Y[ok].reset_index(drop=True); F=F[ok]; hi=hi[ok]; mu=mu[ok]; sg=sg[ok]*1.05
    mm=np.where(F,mu*1.8+32,mu)[:,None]; ss=np.where(F,sg*1.8,sg)[:,None]; ex=np.where(hi,Y.M,Y.m); exr=half_up(np.where(F,ex*1.8+32+1e-9,ex))[:,None]; none=(np.abs(ex)>=99)[:,None]; exr=np.where(none,np.where(hi[:,None],-999,999),exr)
    df=7; k=np.sqrt((df-2)/df); lo=np.where(LO[Y.ev]<=-900,-998,LO[Y.ev]); h2=np.where(HI[Y.ev]>=900,998,HI[Y.ev])
    le=lambda x:np.where(exr>x,0,tdist.cdf((x+.5-mm)/ss/k,df))      # final maximum <= x
    ge=lambda x:np.where(exr<x,0,1-tdist.cdf((x-.5-mm)/ss/k,df))    # final minimum >= x
    P=np.where(hi[:,None],le(h2)-le(lo-1),ge(lo)-ge(h2+1)); P=np.clip(P,0,1); return Y,P/np.maximum(P.sum(1,keepdims=True),1e-9)
if __name__=="__main__":
    Y,P=chances(X,meta); w=Y.w.astype(int).values; r=np.arange(len(Y)); ls=-np.log(np.clip(P[r,w],1e-4,1)); print(len(Y)); print("log score by hour"); print(pd.Series(ls).groupby([Y.kind.values,Y.h.values]).mean().unstack(0).iloc[::3].round(3).T.to_string())
    ix={(a,b):i for i,(a,b) in enumerate(zip(Y.ev,Y.h))}; T=pd.read_pickle("trades.pkl"); T=T[(T.c>.02)&(T.c<.97)&(T.date<=dt.date(2026,12,17))&(T.h>=-29)&(T.h<23)]; hh=np.floor(T.h).astype(int); i=np.array([ix.get(q,-1) for q in zip(T.ev,hh)]); T=T[i>=0].copy(); i=i[i>=0]
    p=P[i,T.mk.values]; T["pm"]=np.where(T.bet==1,p,1-p); T["g"]=T.pm-T.c; T["cost"]=(T.c*T["size"]).astype(float); T["pnl"]=(T.won-T.c-.01*T.c*(1-T.c)).astype(float); T.to_pickle("tape.pkl"); print(len(T),"trades with a model price")

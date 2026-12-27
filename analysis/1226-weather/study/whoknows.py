"""who buys just before an airport's report as if they knew it?  No on a range that the next report rules out, bought 2 to 25 minutes before that report's own time; and the same wallet's buys that it didn't rule out"""
from base import *
import gc
E=events(); meta=pd.read_pickle("meta.pkl"); meta=meta[meta.st.notna()&(meta.w>=0)&(meta.kind=="high")]; R=pd.read_pickle("reports.pkl"); R=R[(R.typ=="METAR")|(R.typ=="?")]
us={}
for s,g in R.groupby("st"): c=((g.t//60)%60).value_counts(normalize=True); us[s]=set(c[c>.05].index)
G={s:g.sort_values("t") for s,g in R.groupby("st")}
T=pd.read_pickle("trades.pkl"); T=T[(T.buy==1)&(T.c>.02)&(T.c<.95)&T.ev.isin(set(meta.ev))][["ev","mk","ts","bet","c","size","wallet","won"]]; T["wallet"]=T.wallet.astype(str); T=T.sort_values(["ev","ts"]); idx=T.groupby("ev").indices; print(len(T),"trades"); out=[]
tv=T.ts.values.astype("int64"); 
for r in meta.itertuples():
    if r.ev not in idx or r.st not in G: continue
    ii=idx[r.ev]; ts=tv[ii]; g=G[r.st]; q=g[(g.t>=r.t0)&(g.t<r.t1)]; q=q[((q.t//60)%60).isin(us[r.st])]
    if len(q)<8: continue
    t=q.t.values.astype("int64"); v=np.array([float(value(x,r.unit)) for x in q.v]); M=np.maximum.accumulate(v); b=np.array([x[1] for x in E[r.ev]["b"]],float); lo=np.array([x[0] for x in E[r.ev]["b"]],float)
    k=np.searchsorted(t,ts+120); ok=(k<len(t))&(k>0); kk=np.minimum(k,len(t)-1); wait=t[kk]-ts; ok&=(wait<=1500); j=ii[ok]; k=kk[ok]; mk=T.mk.values[j]; dead=(M[k]>b[mk])&(M[k-1]<=b[mk]); alive=M[k-1]<=b[mk]; new=(M[k]>M[k-1])&(M[k]>=lo[mk])&(M[k]<=b[mk]); out.append(pd.DataFrame(dict(i=j,wait=wait[ok],dead=dead,alive=alive,new=new,h=(ts[ok]-r.t0)/3600,st=r.st)))
O=pd.concat(out); X=T.iloc[O.i.values].reset_index(drop=True); X=pd.concat([X,O.reset_index(drop=True)],axis=1); X=X[X.alive]; X["e"]=(X.won-X.c-.01*X.c*(1-X.c)).astype(float); X["usd"]=X.c*X["size"]; X["pnl"]=X.e*X["size"]; X.to_pickle("whoknows.pkl")
N=X[X.bet==0]; print("No bought 2-25 min before a report:",len(N),"share ruled out by it",round(N.dead.mean(),3),"| Yes bought:",len(X)-len(N),"share where the report enters the range",round(X[X.bet==1].new.mean(),3))
X["hit"]=np.where(X.bet==0,X.dead,X.new); w=X.groupby("wallet").agg(n=("hit","size"),hits=("hit","sum"),usd=("usd","sum"),pnl=("pnl","sum"),c=("c","mean"),wait=("wait","median"),cities=("st","nunique"),h=("h","median")); w["rate"]=w.hits/w.n; w=w[(w.n>=60)]; b=X.hit.mean(); w["z"]=(w.hits-w.n*b)/np.sqrt(w.n*b*(1-b)); print("base rate",round(b,3)); print(w.sort_values("z",ascending=False).head(25).round(2).to_string())

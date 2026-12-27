"""value of knowing the next report ten minutes early, by airport, old and new days (tape), next to the public view"""
import gearlyold as G0
from gearlyold import *
t0=pd.read_pickle("meta.pkl").set_index("ev").t0; TR=T.copy(); TR["t0"]=t0.reindex(TR.ev).values; m=pd.read_pickle("meta.pkl").set_index("ev").w; w_=m.reindex(TR.ev).values; TR=TR[np.isfinite(w_)]; TR["won"]=((TR.mk.values==w_[np.isfinite(w_)])==(TR.bet.values==1)); G0.TR=TR
D,P0=rows("ge2_480.pkl"); D6,P6=rows("ge2_-600.pkl"); k6=pd.Series(np.arange(len(D6)),index=D6.ev.values.astype("int64")*1000+D6.q.values).reindex(D.ev.values.astype("int64")*1000+D.q.values).values; ok=np.isfinite(k6); PE=np.full(P0.shape,np.nan,"float32"); PE[ok]=P6[k6[ok].astype(int)]
hi=(D.kind.values=="high")&(D.h.values>=8)&(D.h.values<20)&np.isfinite(P0).all(1)&np.isfinite(PE).all(1); i=np.where(hi)[0]; Q=np.full(P0.shape,np.nan); Q[i]=np.concatenate([market(D.ev.values[j],D.tau.values[j].astype("int64"))[0] for j in np.array_split(i,20)]); s=Q.sum(1); hi&=np.isfinite(Q).all(1)&(s>.7)&(s<1.5); Q=Q/s[:,None]; cls=np.searchsorted([x[0] for x in WTS["high"]],D.h.values,side="right"); W=np.array([x[1] for x in WTS["high"]])[np.minimum(cls,6)]
def fair(A):
    a=W[:,:1]*L(A)+W[:,1:2]*L(np.clip(Q,1e-4,1))+W[:,2:]*L(P0); a-=a.max(1,keepdims=True); p=np.exp(a); return p/p.sum(1,keepdims=True)
B={"early":tape(D,fair(PE),hi,.08),"public":tape(D,fair(P0),hi,.08)}; out=pd.DataFrame()
for n,g in B.items():
    for a,(x,y) in {"old":(dt.date(2026,11,12),CUT),"new":(CUT,dt.date(2026,12,27))}.items():
        z=g[(g.d>=x)&(g.d<y)]; out[f"{n} {a}"]=(z.groupby("st").pnl.sum()/(y-x).days).round(1); 
z=B["early"]; q=z.groupby(["st","d"]).pnl.sum().unstack(fill_value=0); out["t early"]=(q.mean(1)/q.std(axis=1)*q.shape[1]**.5).round(1); out["bets a day"]=(z.groupby("st").size()/45).round(1); out["all"]=(z.groupby("st").pnl.sum()/45).round(1)
print(out.sort_values("all",ascending=False).to_string())

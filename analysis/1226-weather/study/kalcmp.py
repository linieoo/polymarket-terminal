"""Kalshi's mean (its own station difference taken off, learned on earlier days only) next to Polymarket's mean and ours: errors by hour, weights.  US airports only"""
import io,contextlib,sys; sys.argv=["x"]
with contextlib.redirect_stdout(io.StringIO()): from acc import *
D=load("day.pkl"); D=D[D.st.str.startswith("K")&(D.h>=-24)&(D.h<=18)].reset_index(drop=True); ev=D.ev.values; q=mids(ev,D.tau.values.astype("int64")); s=q.sum(1); F=FU[ev]
step=np.where(F,2,1)[:,None]; mid=np.where(LO[ev]<=-900,HI[ev]-(step-1)/2,np.where(HI[ev]>=900,LO[ev]+(step-1)/2,(LO[ev]+HI[ev])/2)); C=np.where(F[:,None],(mid-32)/1.8,mid); D["mk"]=(q*C).sum(1)/s; D["ok"]=np.isfinite(s)&(s>.8)&(s<np.where(D.kind=="high",1.3,2.2)); D["us"]=np.where(D.kind=="high",np.fmax(D.M,D.mu+D.sh),np.fmin(D.M,D.mu+D.sh))
K=pd.read_pickle("kalshi_h.pkl"); K=K[K.mu.notna()].sort_values("t"); G={k:(g.t.values,g.mu.values,g.sd.values) for k,g in K.groupby(["st","kind","d"])}; V=K.drop_duplicates(["st","kind","d"]).set_index(["st","kind","d"]).val
def at(st,kd,d,tau):
    z=G.get((st,kd,d)); 
    if z is None: return np.nan,np.nan
    i=np.searchsorted(z[0],tau,side="right")-1
    return (z[1][i],z[2][i]) if i>=0 and tau-z[0][i]<7300 else (np.nan,np.nan)
X=[at(*r) for r in zip(D.st,D.kind,D.d,D.tau)]; D["kf"]=[x[0] for x in X]; D["ksd"]=[x[1]/1.8 for x in X]; D["kc"]=(D.kf-32)/1.8; D["kval"]=(V.reindex(pd.MultiIndex.from_arrays([D.st,D.kind,D.d])).values-32)/1.8
# station difference: Kalshi's result less our reports' extreme, mean of earlier days (needs 8)
one=D.drop_duplicates(["st","kind","d"]).sort_values("d").copy(); one["dif"]=one.kval-one.D; one["off"]=one.groupby(["st","kind"]).dif.transform(lambda x:x.clip(-3,3).shift(1).expanding(5).mean()); one["osd"]=one.groupby(["st","kind"]).dif.transform("std"); o=one.set_index(["st","kind","d"]); k=pd.MultiIndex.from_arrays([D.st,D.kind,D.d]); D["off"]=o.off.reindex(k).values; D["ka"]=D.kc-D.off
print("Kalshi's result less the reports' extreme (C):"); print(one.groupby(["kind","st"]).dif.agg(["mean","std","count"]).round(2).unstack(0).to_string())
f=np.where(D.kind=="high",np.fmax(D.M,D.ka),np.fmin(D.M,D.ka)); D["ka"]=np.where(np.isfinite(D.ka),f,np.nan); D.to_pickle("kalcmp.pkl")
def ols(y,*c):
    A=np.column_stack(c); b=np.linalg.lstsq(A,y,rcond=None)[0]; r=y-A@b; return b,b/np.sqrt(np.diag(np.linalg.inv(A.T@A))*r.var())
for kd in ("high","lowe"):
    for h in (-12,-9,-6,-3,0,3,5,7,8,9,10,11,12,13,14):
        g=D[(D.kind==kd)&(D.h==h)&D.ok&D.ka.notna()&D.us.notna()]
        if len(g)<60: continue
        y=(g.D-g.mk).values; b,t=ols(y,(g.ka-g.mk).values,(g.us-g.mk).values); print(kd,h,len(g),"| error: ours %.3f Polymarket %.3f Kalshi %.3f"%tuple(np.abs(g[c]-g.D).mean() for c in ("us","mk","ka")),"| next to Polymarket: Kalshi x %.2f (t %.1f), ours x %.2f (t %.1f) -> %.3f"%(b[0],t[0],b[1],t[1],np.abs(g.mk+b[0]*(g.ka-g.mk)+b[1]*(g.us-g.mk)-g.D).mean()),"| same airport only: Poly %.3f Kalshi %.3f"%tuple(np.abs(g[~g.st.isin(["KLGA","KORD","KDAL"])][c]-g[~g.st.isin(["KLGA","KORD","KDAL"])].D).mean() for c in ("mk","ka")))

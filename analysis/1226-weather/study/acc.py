"""our mean against the market's mean on the same markets: by hour, region, station; how the two errors go together"""
from dayeval import *
D=load("day.pkl"); D=D[D.h.isin([-30,-24,-18,-12,-6,0,3,6,8,10,12])].reset_index(drop=True); ev=D.ev.values; q=mids(ev,D.tau.values.astype("int64")); s=q.sum(1)
F=FU[ev]; mid=np.where(LO[ev]<=-900,HI[ev]-.5,np.where(HI[ev]>=900,LO[ev]+.5,(LO[ev]+HI[ev])/2)); step=np.where(F,2,1)[:,None]; mid=np.where(LO[ev]<=-900,HI[ev]-(step-1)/2-.5*0,np.where(HI[ev]>=900,LO[ev]+(step-1)/2,(LO[ev]+HI[ev])/2)); C=np.where(F[:,None],(mid-32)/1.8,mid)
D["mk"]=(q*C).sum(1)/s; D["ok"]=np.isfinite(s)&(s>.8)&(s<np.where(D.kind=="high",1.3,2.2)); f=np.where(D.kind=="high",np.fmax(D.M,D.mu+D.sh),np.fmin(D.M,D.mu+D.sh)); D["us"]=f; D["F"]=F
REG={}
for s_ in D.st.unique(): REG[s_]="US" if s_[0]=="K" else "Europe" if s_[0] in "ELU" and s_ not in("UUWW",) else "China+Korea+Japan+Taiwan" if s_[0] in "ZR" and s_[:2]!="RP" else "other"
D["reg"]=D.st.map(REG); D["e1"]=D.us-D.D; D["e2"]=D.mk-D.D
if __name__=="__main__":
    for k in ("high","lowe"):
        g=D[(D.kind==k)&D.ok]; print("\n==",k); T=g.groupby("h").apply(lambda x:pd.Series(dict(n=len(x),us=x.e1.abs().mean(),mkt=x.e2.abs().mean(),bias_us=x.e1.mean(),bias_mkt=x.e2.mean(),corr=np.corrcoef(x.e1,x.e2)[0,1],best_w=((x.e2-x.e1)*x.e2).sum()/((x.e2-x.e1)**2).sum()))); print(T.round(2).T.to_string())
        for r,x in g[g.h.isin([-24,-12,0])].groupby("reg"): print(r,len(x),"us",round(x.e1.abs().mean(),2),"market",round(x.e2.abs().mean(),2),"weight of ours",round(((x.e2-x.e1)*x.e2).sum()/((x.e2-x.e1)**2).sum(),2))
        x=g[g.h.isin([-24,-12,0])]; T=x.groupby("st").apply(lambda x:pd.Series(dict(n=len(x),us=x.e1.abs().mean(),mkt=x.e2.abs().mean(),w=((x.e2-x.e1)*x.e2).sum()/((x.e2-x.e1)**2).sum()))); T["ratio"]=T.us/T.mkt; print(T.sort_values("ratio").round(2).T.to_string())

import sys; sys.path.insert(0,"/home/user/audit/work"); import pandas as pd,numpy as np,fair01
from scipy.stats import t as TD
off=pd.read_pickle("/home/user/audit/work/off.pkl"); K15={int(s.rsplit("-",1)[1]):(k,v) for s,k,v in zip(off.index,off.k,off.final) if "-15m-" in s and k==k and v==v}
X=pd.read_pickle("/tmp/feat_all.pkl").dropna(subset=["a1p","b1p"]); X=X[X.ts-X.exch_ts<=400]; A=X[X.series=="15"].copy(); B=X[X.series=="5"].copy(); A["s5"]=A.start+600; A=A[A.secs_left<=295]
M=pd.merge_asof(A.sort_values("ts"),B[["ts","start","a1p","b1p"]].rename(columns={"start":"s5","a1p":"a5","b1p":"b5"}).sort_values("ts"),on="ts",by="s5",direction="nearest",tolerance=300).dropna(subset=["a5"]); rows=[]
for s,g in M.groupby("start"):
    s5=s+600
    if s not in K15 or s5 not in fair01.O5.index: continue
    f=fair01.fair(s5,s5+2,s5+297)
    if f is None: continue
    tg,pm,z,sd,lead=f; i=np.clip((g.ts.values-tg[0])//100,0,len(tg)-1).astype(int); rows.append(g.assign(sd=sd[i],K5=fair01.O5.k[s5],K15=K15[s][0],up=float(K15[s][1]>=K15[s][0])))
D=pd.concat(rows).sort_values(["start","ts"]).reset_index(drop=True); D["m5"]=(D.a5+D.b5)/2; D["m15"]=(D.a1p+D.b1p)/2; z5=TD.ppf(D.m5.clip(.005,.995),5); D["imp"]=TD.cdf(z5+(D.K5-D.K15)/D.sd,5); D["gap"]=D.imp-D.m15; print("windows",D.start.nunique(),"rows",len(D))
def fut(h,c="m15"):
    q=D[["start","ts"]].copy(); q["ts"]+=h; q["i"]=np.arange(len(q)); return pd.merge_asof(q.sort_values("ts"),D[["start","ts",c]].sort_values("ts"),on="ts",by="start",direction="nearest",tolerance=700).sort_values("i")[c].values
for h in (1000,2000,5000,15000,30000): D[f"f{h}"]=fut(h)-D.m15; D[f"i{h}"]=fut(h,"imp")-D.imp
Q=D[D.secs_left.between(15,290)&D.m5.between(.03,.97)&D.m15.between(.05,.95)]; print("gap sd %.3f; corr of the gap with the 15m move after 1/2/5/15/30 s"%Q.gap.std(),[round(Q.gap.corr(Q[f"f{h}"]),3) for h in (1000,2000,5000,15000,30000)],"; with minus the implied move",[round(-Q.gap.corr(Q[f"i{h}"]),3) for h in (1000,2000,5000,15000,30000)])
Q=Q.assign(gb=pd.cut(Q.gap,[-1,-.08,-.05,-.03,-.015,.015,.03,.05,.08,1])); g=Q.groupby("gb",observed=True); print((100*g[["gap","f1000","f2000","f5000","f15000","f30000"]].mean()).round(2).assign(n=g.size(),w=g.start.nunique()).to_string())
fee=lambda p:.05*p*(1-p)
for X in (.0,.01,.02,.03,.05,.08):
    a=D.a1p; b=1-D.b1p; eu=D.imp-a-fee(a); ed=(1-D.imp)-b-fee(b); u=(eu>=X)&(eu>=ed)&D.secs_left.between(8,290)&a.between(.05,.95); d=(ed>=X)&(ed>eu)&D.secs_left.between(8,290)&b.between(.05,.95); S=D[u|d].copy(); S["u"]=u[u|d]; last={}; keep=[]
    for i,s,t in zip(S.index,S.start.values,S.ts.values):
        if t-last.get(s,-1e18)>=10000: keep.append(i); last[s]=t
    S=S.loc[keep]; ask=np.where(S.u,S.a1p,1-S.b1p); m=lambda h:np.where(S.u,S.m15+S[f"f{h}"],1-S.m15-S[f"f{h}"]); win=np.where(S.u,S.up,1-S.up); r=win-ask-fee(ask); w=pd.Series(r).groupby(S.start.values).sum()
    print(f"gap after fee >= {X}: {len(S)} buys in {S.start.nunique()}w at {ask.mean():.2f} | 2 s {100*np.nanmean(m(2000)-ask-fee(ask)):+.2f}c 15 s {100*np.nanmean(m(15000)-ask-fee(ask)):+.2f}c final {100*r.mean():+.2f}c t {w.mean()/w.std()*len(w)**.5:+.1f}")

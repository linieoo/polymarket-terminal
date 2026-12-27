"""who moves first?  lead1.py NAME   changes of each price in the next minutes against the gap between both, by group and phase"""
import sys, numpy as np, pandas as pd
M=pd.read_pickle(sys.argv[1]+"_M.pkl"); M["k"]=(M.kb+M.ka)/2; M["wide"]=M.ka-M.kb; key=M.slug+"#"+M.mk.astype(str); M["id"]=pd.factorize(key)[0]; M=M.sort_values(["id","t"],kind="stable")
for h in (1,3,10,30): M[f"dp{h}"]=M.groupby("id").p.shift(-h)-M.p; M[f"dk{h}"]=M.groupby("id").k.shift(-h)-M.k
M["gap"]=M.k-M.p; M["usual"]=M.groupby("id").gap.transform(lambda z:z.shift(1).rolling(120,min_periods=10).mean()); M["fresh"]=M.gap-M.usual
M["phase"]=np.where(M.t<M.start-3*3600,"early",np.where(M.t<M.start,"last 3 h","in play")); M=M[(M.t<M.end-120)&(M.p>.03)&(M.p<.97)&(M.wide<=.1)&(M.wide>=0)&M.gap.abs().lt(.3)]
def fit(x,y,g):
    ok=np.isfinite(x)&np.isfinite(y); x,y,g=x[ok],y[ok],g[ok]
    if len(x)<500: return np.nan,np.nan
    b=(x*y).sum()/(x*x).sum(); e=(y-b*x)*x; s=np.bincount(g,e); return b,b/(np.sqrt((s**2).sum())/(x*x).sum()+1e-12)
print("share of the gap that each side closes in the next minutes (P = Polymarket moves to Kalshi, K = Kalshi moves to Polymarket), t by game")
for g,z in M.groupby("g"):
    for ph,w in z.groupby("phase"):
        gi=pd.factorize(w.slug)[0]
        if len(w)<1000: continue
        o=[]
        for h in (1,3,10,30):
            p=fit(w.gap.values,w[f"dp{h}"].values,gi); k=fit(-w.gap.values,w[f"dk{h}"].values,gi); o.append(f"{h}m P {100*p[0]:3.0f}% ({p[1]:4.1f}) K {100*k[0]:3.0f}% ({k[1]:4.1f})")
        print(f"{g:21s} {ph:8s} {w.slug.nunique():3d} games, Kalshi's spread {100*w.wide.median():.1f}c, |gap| {100*w.gap.abs().mean():.1f}c, over 3c {100*(w.gap.abs()>.03).mean():2.0f}% | "+" | ".join(o))

"""real buys on Polymarket that Kalshi's price of the minute before called cheap: what they earned to the end.  money1.py NAME [DELAY minutes]"""
import sys, numpy as np, pandas as pd
M=pd.read_pickle(sys.argv[1]+"_M.pkl"); T=pd.read_pickle(sys.argv[1]+"_T.pkl"); DL=int(sys.argv[2]) if len(sys.argv)>2 else 0; M["k"]=(M.kb+M.ka)/2; M["wide"]=M.ka-M.kb
T["t"]=T.ts//60*60-60*DL; T=T.merge(M[["slug","mk","t","k","wide","p"]],on=["slug","mk","t"],how="left"); T=T[T.k.notna()&(T.wide<=.06)&(T.wide>=0)&T.won.isin([0,1])&(T.ts<T.end-60)]; T["f"]=np.where(T.yes==1,T.k,1-T.k); T["fee"]=.05*T.c*(1-T.c); T["e"]=T.f-T.c-T.fee; T["pnl"]=T.won-T.c-T.fee; T["phase"]=np.where(T.ts<T.start-3*3600,"early",np.where(T.ts<T.start,"last 3 h","in play")); T=T[(T.c>.03)&(T.c<.97)]
def line(x):
    if len(x)<15: return f"{len(x)} buys"
    q=x.groupby("slug").pnl.agg(["sum","size"]); t=q["sum"].sum()/np.sqrt((q["sum"]**2).sum()); r=(20/x.c*x.pnl); return f"{len(x):6d} buys in {x.slug.nunique():3d} games, paid {x.c.mean():.2f}, said {x.f.mean():.2f}, won {x.won.mean():.2f}, {100*x.pnl.mean():+5.1f}c (t {t:+.1f}), {100*r.sum()/(20*len(x)):+.0f}%"
print("all real buys, by group; then only what Kalshi's price of the minute before calls cheap after the fee")
for g,z in T.groupby("g"):
    for ph,w in z.groupby("phase"):
        if len(w)<200: continue
        print(f"{g} {ph}: all {line(w)}"); 
        for e in (.01,.02,.04,.08):
            x=w[(w.e>=e)&(w.e<.25)]; one=x.sort_values("ts").drop_duplicates(["slug","mk","yes"]); print(f"     from {100*e:.0f}c: {line(x)} | first one a side: {line(one)}")

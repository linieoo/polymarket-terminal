"""our own forecast next to the price of real trades, all airports: won ~ price + gap to our chance, by period and hours; negative = the price is right to stay away from the public models, and not yet far enough.
ownlogit.py kind [ours=day_mos2.pkl] [us|world|all]"""
import sys; KIND=sys.argv[1]; FN=sys.argv[2] if len(sys.argv)>2 else "day_mos2.pkl"; WHO=sys.argv[3] if len(sys.argv)>3 else "all"; sys.argv=["x"]
from dayeval import *
D=load(FN); D=D[D.kind==KIND].drop_duplicates(["ev","h"],keep="last").reset_index(drop=True); D=D[D.st.str.startswith("K") if WHO=="us" else ~D.st.str.startswith("K") if WHO=="world" else D.st.notna()].reset_index(drop=True); PM=chances(D); hs=np.array(sorted(D.h.unique())); key={(e,h):i for i,(e,h) in enumerate(zip(D.ev.values,D.h.values))}
T=pd.read_pickle("trades.pkl"); T=T[(T.kind==KIND)&T.ev.isin(D.ev.unique())&(T.c>.02)&(T.c<.98)].copy(); t0=meta.t0.reindex(T.ev).values; T["h"]=(T.ts.values-t0)/3600.; T=T[(T.h>=hs[0])&(T.h<13)]; T["hh"]=np.floor(T.h).astype(int); i=np.array([key.get((e,hs[max(np.searchsorted(hs,h,side="right")-1,0)]),-1) for e,h in zip(T.ev,T.hh)]); T=T[i>=0]; i=i[i>=0]
T["y"]=np.where(T.bet==1,T.won,1-T.won).astype(float); T["pc"]=np.where(T.bet==1,T.c,1-T.c); T["po"]=PM[i,T.mk.values]
G=T.groupby(["ev","mk","hh"]).agg(y=("y","first"),pc=("pc","mean"),po=("po","mean"),h=("h","mean"),date=("date","first")).reset_index(); G=G[G.po.notna()]
src2=open("kallogit.py").read(); a=src2.index("def logit("); b=src2.index("print(KIND,TAB"); exec(src2[a:b]); lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996)))
print(KIND,FN,WHO,G.ev.nunique(),"markets",G.date.min(),G.date.max()); P_=pd.to_datetime(G.date)
for h0,h1 in ((-37,-24),(-24,-12),(-12,-6),(-6,0),(0,5),(5,9),(9,13),(-37,13)):
    line=f"hours {h0:3d}..{h1:3d}: "
    for nm,m in (("all",P_>="2026-10-01"),("to 9 Nov",P_<"2026-11-10"),("10-27 Nov",(P_>="2026-11-10")&(P_<"2026-11-28")),("28 Nov-11 Dec",(P_>="2026-11-28")&(P_<"2026-12-12")),("since",P_>="2026-12-12")):
        g=G[(G.h>=h0)&(G.h<h1)&m&(G.pc>.02)&(G.pc<.98)]
        if len(g)<300: line+=f"| {nm}: -"; continue
        F=np.column_stack([np.ones(len(g)),lo(g.pc.values),lo(g.po.values)-lo(g.pc.values)]); x,se=logit(g.y.values,F,pd.factorize(g.date)[0]); line+=f"| {nm}: {x[1]:.2f} {x[2]:+.2f} (t {x[2]/se[2]:+.1f}) "
    print(line)

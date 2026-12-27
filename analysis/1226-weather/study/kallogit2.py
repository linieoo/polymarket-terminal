"""both opinions at once on real trades of US markets: price, gap to Kalshi, gap to our own forecast (weather models, learned on last winter).  kallogit2.py kind [stations out]"""
import sys; KIND=sys.argv[1]; OUT=sys.argv[2] if len(sys.argv)>2 else "-"; sys.argv=["x",KIND,"day_kal2.pkl","0",OUT]
src=open("kaltape.py").read().split("def line(")[0].replace('sys.argv=["x"]',"sys.argv=['x']"); exec(src); T["k"]=T.p
S=pd.concat([pd.read_pickle("day_stackold.pkl"),pd.read_pickle("day_stack.pkl")]); S.to_pickle("/tmp/st_all.pkl"); D2=load("/tmp/st_all.pkl"); D2=D2[(D2.kind==KIND)&D2.ev.isin(T.ev.unique())].drop_duplicates(["ev","h"],keep="last").reset_index(drop=True); P2=chances(D2); hs=sorted(D2.h.unique()); key2={(e,h):i for i,(e,h) in enumerate(zip(D2.ev.values,D2.h.values))}
hs=np.array(hs); i=np.array([key2.get((e,hs[max(np.searchsorted(hs,h,side="right")-1,0)]),-1) for e,h in zip(T.ev,T.h)]); T=T[i>=0]; i=i[i>=0]; py=P2[i,T.mk.values]; T["o"]=np.where(T.bet==1,py,1-py)
exec("import numpy as np"); src2=open("kallogit.py").read(); a=src2.index("def logit("); b=src2.index("print(KIND,TAB"); exec(src2[a:b])
lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996)))
T["y"]=np.where(T.bet==1,T.won,1-T.won); T["pc"]=np.where(T.bet==1,T.c,1-T.c); T["pk"]=np.where(T.bet==1,T.k,1-T.k); T["po"]=np.where(T.bet==1,T.o,1-T.o); T["hh"]=np.floor(T.h)
G=T.groupby(["ev","mk","hh"]).agg(y=("y","first"),pc=("pc","mean"),pk=("pk","mean"),po=("po","mean"),h=("h","mean"),date=("date","first")).reset_index(); print(KIND,"without",OUT,G.ev.nunique(),"markets",G.date.min(),G.date.max(),"hours of our forecast",hs.min(),hs.max(),len(hs))
for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(-14,13)):
    g=G[(G.h>=h0)&(G.h<h1)&(G.pc>.02)&(G.pc<.98)]
    if len(g)<200: continue
    F=np.column_stack([np.ones(len(g)),lo(g.pc.values),lo(g.pk.values)-lo(g.pc.values),lo(g.po.values)-lo(g.pc.values)]); b,se=logit(g.y.values,F,pd.factorize(g.date)[0]); print(f"hours {h0}..{h1}: price {b[1]:.2f}, Kalshi's gap {b[2]:+.2f} (t {b[2]/se[2]:+.1f}), our own {b[3]:+.2f} (t {b[3]/se[3]:+.1f})  n {len(g)}")

"""follow Kalshi on real Polymarket offers (recorded books 18-26 Dec): first time a side is cheap enough, one buy per range and side.  kalbook.py kind FILE [w of Polymarket's middle] [stations out]"""
import sys; KIND,FN=sys.argv[1],sys.argv[2]; WP=float(sys.argv[3]) if len(sys.argv)>3 else 0.; OUT=sys.argv[4].split(",") if len(sys.argv)>4 else []; sys.argv=["x"]
from dayeval import *
D=load(FN); D=D[(D.kind==KIND)&~D.st.isin(OUT)&(D.d>=dt.date(2026,12,17))].reset_index(drop=True); PM=chances(D); key={(e,h):i for i,(e,h) in enumerate(zip(D.ev.values,D.h.values))}
B=pd.read_pickle("booksq.pkl"); B=B[B.ev.isin(D.ev.unique())].copy(); t0=meta.t0.reindex(B.ev).values; B["h"]=(B.t.values-t0)/3600.; B=B[(B.h>=-14)&(B.h<18)]; B["row"]=[key.get((e,int(np.floor(h))),-1) for e,h in zip(B.ev,B.h)]; B=B[B.row>=0].sort_values("t"); B["p"]=PM[B.row.values,B.mk.values]; B["w"]=D.w.values[B.row.values]; B["d"]=D.d.values[B.row.values]; B["st"]=D.st.values[B.row.values]
B["bid"]=B.bid.astype(float).fillna(0); B["ask"]=B.ask.astype(float).fillna(1); lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996))); m=(B.bid+B.ask)/2
if WP>0: B["p"]=1/(1+np.exp(-(WP*lo(m)+(1-WP)*lo(B.p))))
gap=B.groupby(["ev","mk"]).t.diff().median(); print(KIND,FN,"weight of Polymarket's middle",WP,"without",OUT,"|",B.ev.nunique(),"markets, looks every",gap,"s")
Y=pd.DataFrame(dict(ev=B.ev,mk=B.mk,side="Yes",h=B.h,d=B.d,st=B.st,c=B.ask,p=B.p,won=(B.w==B.mk).astype(float),sp=B.ask-B.bid)); N=pd.DataFrame(dict(ev=B.ev,mk=B.mk,side="No",h=B.h,d=B.d,st=B.st,c=1-B.bid,p=1-B.p,won=(B.w!=B.mk).astype(float),sp=B.ask-B.bid)); L=pd.concat([Y,N]); L=L[(L.c>.03)&(L.c<.95)]; L["g"]=L.p-L.c-fee(L.c); L["e"]=L.won-L.c-fee(L.c)
def line(x,nm):
    if len(x)<10: return
    q=x.groupby("d").e.sum(); se=np.sqrt((q**2).sum())/len(x); u=20*(x.e/x.c); print(f"  {nm:30s} {len(x):4d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% | $20 each: {u.sum():+.0f} | days up {(q>0).sum()}/{len(q)}")
if __name__=="__main__":
    for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17),(-6,13)):
        for e0 in (.04,.07,.1):
            g=L[(L.h>=h0)&(L.h<h1)&(L.g>=e0)].sort_values("h")
            for nm in ("Yes","No"): line(g[g.side==nm].drop_duplicates(["ev","mk"]),f"{h0}..{h1} edge {e0}+ {nm}")

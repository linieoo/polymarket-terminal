"""money on Polymarket's real offers with Kalshi's price of the same minute.  kalmoney.py kind [w of Polymarket's middle] [stations out] [every]"""
import sys; KIND=sys.argv[1]; WP=float(sys.argv[2]) if len(sys.argv)>2 else .5; OUT=sys.argv[3].split(",") if len(sys.argv)>3 else []; WID=float(sys.argv[4]) if len(sys.argv)>4 else 1.; sys.argv=["x"]
from dayeval import *
X=pd.read_pickle(f"kalreal_{KIND}.pkl"); X=X[~X.st.isin(OUT)].reset_index(drop=True); X["fa"]=WID; P=chances(X); b=np.nan_to_num(np.array(X.bid.tolist())); a=np.array(X.ask.tolist()); a=np.where(np.isfinite(a),a,1.); mid=(a+b)/2 if KIND=="high" else b+(a-b)/4
lo=lambda p:np.log(np.clip(p,.004,.996)/(1-np.clip(p,.004,.996))); FP=1/(1+np.exp(-(WP*lo(mid)+(1-WP)*lo(P)))); r=np.arange(len(X)); W=X.w.values
def table(h):
    out=[]
    n=len(X)
    for yes in (1,0):
        c=a if yes else 1-b; p=FP if yes else 1-FP; g=p-c-fee(c); i,j=np.where((c>.03)&(c<.95)&(g>-.02)); out.append(pd.DataFrame(dict(ev=X.ev.values[i],st=X.st.values[i],mk=j,side="Yes" if yes else "No",d=X.d.values[i],h=X.h.values[i],t=X.t.values[i],c=c[i,j],p=p[i,j],g=g[i,j],sp=(a-b)[i,j],won=((W[i]==j)==bool(yes)).astype(float))))
    L=pd.concat(out); L["e"]=L.won-L.c-fee(L.c); return L.sort_values("t")
def line(x,nm):
    if len(x)<10: return
    q=x.groupby("d").e.sum(); se=np.sqrt((q**2).sum())/len(x); u=20*(x.e/x.c); print(f"  {nm:30s} {len(x):4d} bets, paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (t {x.e.mean()/se:+.1f}) {100*(x.e/x.c).mean():+4.0f}% | $20 each: {u.sum():+.0f} | days up {(q>0).sum()}/{len(q)}")
if __name__=="__main__":
    L=table(0); print(KIND,"weight of Polymarket's middle",WP,"without",OUT,"width",WID,"|",X.ev.nunique(),"markets")
    for h0,h1 in ((-14,-6),(-6,0),(0,5),(5,9),(9,13),(13,17),(-14,13)):
        for e0 in (.04,.07,.1):
            g=L[(L.h>=h0)&(L.h<h1)&(L.g>=e0)]
            for nm in ("Yes","No"): line(g[g.side==nm].drop_duplicates(["ev","mk"]),f"{h0}..{h1} edge {e0}+ {nm}")

"""follow Kalshi (hourly prices) on real Polymarket offers, 18-26 Dec: hold to the end or sell when the bid reaches the fair price; one position per range and side.  kalexit.py FILE w edge [h0 h1]"""
import sys; FN,WP,E0=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]); H0,H1=(int(sys.argv[4]),int(sys.argv[5])) if len(sys.argv)>5 else (-14,13)
sys.argv=["x","high",FN,str(WP),"KORD,KLGA"]
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open("kalbook.py").read().split("def line(")[0])
L=L.sort_values(["ev","mk","side","t" if "t" in L else "h"]); res=[]
for (ev,mk,side),g in L.groupby(["ev","mk","side"],sort=False):
    c=g.c.values; p=g.p.values; ge=g.g.values; h=g.h.values; b=c-g.sp.values  # what a sale brings now
    i=np.where((ge>=E0)&(h>=H0)&(h<H1))[0]
    if not len(i): continue
    i=i[0]; r=dict(ev=ev,d=g.d.values[0],side=side,h=h[i],c=c[i],p=p[i],won=g.won.values[0]); f=.01*c[i]*(1-c[i]); r["hold"]=r["won"]-c[i]-f
    for nm,x in (("fair",0.),("fair+3c",.03),("fair-2c",-.02)):
        j=np.where((np.arange(len(c))>i)&(b>=p+x)&(b>.02))[0]; r[nm]=(b[j[0]]-.01*b[j[0]]*(1-b[j[0]])-c[i]-f) if len(j) else r["hold"]; r["t_"+nm]=h[j[0]]-h[i] if len(j) else np.nan
    for H in (1,3):
        j=np.where(h>=h[i]+H)[0]; r[f"after{H}h"]=(b[j[0]]-.01*b[j[0]]*(1-b[j[0]])-c[i]-f) if len(j) else r["hold"]
        r[f"mid{H}h"]=((b[j[0]]+c[j[0]])/2-(b[i]+c[i])/2) if len(j) else np.nan
    res.append(r)
X=pd.DataFrame(res); print(f"{FN} w {WP} edge {E0} hours {H0}..{H1}: {len(X)} positions")
for side in ("Yes","No"):
    x=X[X.side==side]; print(" ",side,len(x),f"paid {x.c.mean():.2f} said {x.p.mean():.2f} won {x.won.mean():.2f}"," | ".join(f"{k} {100*x[k].mean():+.1f}c (t {x.groupby('d')[k].sum().sum()/np.sqrt((x.groupby('d')[k].sum()**2).sum()):+.1f}, {100*(x[k]/x.c).mean():+.0f}%)" for k in ("hold","fair","fair+3c","fair-2c","after1h","after3h")),"| the middle moved to us by",f"{100*x.mid1h.mean():+.1f}c in 1 h, {100*x.mid3h.mean():+.1f}c in 3 h","| sold at fair",x["t_fair"].notna().mean().round(2),"after h",x["t_fair"].median())

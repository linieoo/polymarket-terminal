"""lows and highs: buy the favourite (or sell the outsiders) only where bid and offer are close; recorded books 18-26 Dec, one buy a market in each window.  favtight.py kind"""
import sys; KIND=sys.argv[1]; sys.argv=["x",KIND,"30"]
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open("bookrule.py").read().split("CLS=[")[0].replace("sys.argv[2]","'30'"))
mid=(a+b)/2; sp=a-b; r=np.arange(len(D)); top=mid.argmax(1)
def stat(m,c,won,nm):
    x=pd.DataFrame(dict(ev=D.ev.values[m],d=d[m],h=D.h.values[m],c=c[m],won=won[m])).sort_values("h").drop_duplicates("ev"); x["e"]=x.won-x.c-fee(x.c)
    if len(x)<12: return
    q=x.groupby("d").e.sum(); print(f"   {nm}: {len(x):3d} markets paid {x.c.mean():.2f} won {x.won.mean():.2f} {100*x.e.mean():+5.1f}c (se {100*x.e.std()/len(x)**.5:.1f}), {100*(x.e/x.c).mean():+4.0f}% of the money, days up {(q>0).sum()}/{len(q)}")
for h0,h1 in ((-48,-36),(-36,-24),(-24,-12),(-12,-4),(-4,0),(0,4),(4,8),(8,12)):
    g=((D.h>=h0)&(D.h<h1)).values; print(KIND,h0,h1)
    bt,at=b[r,top],a[r,top]
    for s1 in (.03,.06,.12): 
        for p0,p1 in ((.35,.5),(.5,.7),(.35,.8)): stat(g&(at-bt<=s1)&(at>=p0)&(at<p1),at,W==top,f"favourite Yes, spread <= {s1:.2f}, offered at {p0}-{p1}")

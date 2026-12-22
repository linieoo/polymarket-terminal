"""Portfolio of port2.py with a higher bar for underdogs. dogx.py"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import port, port2; base=port.trades
def run(fav,dog,cap=20.):
    def tr(A,minl,**k):
        A=A.copy(); d=A.q<.5; A.loc[d&(A.edge<dog),"edge"]=-1.; A.loc[~d&(A.edge<fav),"edge"]=-1.; k={**k,"m":min(fav,dog)} if "m" in k else k; return base(A,minl,**k)
    port2.trades=tr; P=port2.allsets(); P["d"]=pd.to_datetime(P.ts,unit="s").dt.floor("D"); days=(port2.U("2026-12-21")-port2.U("2026-09-17"))/86400; P["u"]=np.minimum(P.avail,cap); P["p"]=P.u*P.y; P["f"]=P.u*P.free; D=P.groupby("d").p.sum(); cs=D.cumsum(); w=P.f.groupby(P.d).sum(); L=P[P.ts>=port2.U("2026-11-18")]; ld=(port2.U("2026-12-21")-port2.U("2026-11-18"))/86400
    print(f"favourites {100*fav:.0f}c, underdogs {100*dog:.0f}c: {len(P)} buys, ${P.u.sum()/days:.0f}/day, free ${P.f.sum()/days:+.0f} ({100*P.f.sum()/P.u.sum():+.1f}%, t {w.mean()/w.std()*np.sqrt(len(w)):.1f}), raw ${D.sum()/days:+.0f}, sd {D.std():.0f}, ratio {D.mean()/D.std():.2f}, up {100*(D>0).mean():.0f}%, worst {D.min():.0f} | since 18 Nov free ${L.f.sum()/ld:+.0f}/day ({100*L.f.sum()/L.u.sum():+.1f}%) | "+", ".join(f"{k}: {100*v.f.sum()/v.u.sum():+.1f}% ({len(v)})" for k,v in P.groupby("kind")),flush=True)
for a in sys.argv[1:]: run(*[float(x)/100 for x in a.split("/")])

import sys; sys.path.insert(0,"/home/user/audit/hr"); from q15 import *; import warnings; warnings.filterwarnings("ignore")
def pk(T,m,z0,q0,q1,z1=99,l0=10,l1=240):
    X=T[(T.edge>=m)&(T.z>=z0)&(T.z<z1)&(T.q>=q0)&(T.q<=q1)&(T.left>=l0)&(T.left<=l1)]; return X.sort_values(["start","ts"]).groupby("start").first().reset_index()
def ln(P,nm):
    r=P.ret/P.q; e=P.edge/P.q; d=(P.end.max()-P.end.min())/86400; h=P.end<P.end.median(); print(f"{nm:40s} {len(P):4d} buys ({len(P)/d:5.1f}/day) {(P.won==0).sum():3d} lost (calibrated {(1-P.pc).sum():5.1f}) price {P.q.mean():.3f} calibrated {P.pc.mean():.3f} won {P.won.mean():.3f} | real {100*r.mean():+.2f}% (t {r.mean()/r.std()*len(r)**.5:+.1f}), calibrated {100*e.mean():+.2f}% | halves {100*r[h].mean():+.1f}/{100*r[~h].mean():+.1f}")
for ser,step in (("15m",900),("5m",300)):
    X=run(ser,step); print(ser)
    for m,z0,q0,q1 in ((0,.5,.5,.98),(.01,.5,.5,.98),(.02,.5,.5,.98),(.03,.5,.5,.98),(0,1.,.7,.98),(.01,1.,.7,.98),(-1,1.5,.85,.98),(0,1.5,.85,.985),(.005,1.5,.85,.985),(-1,2,.85,.99)): ln(pk(X,m,z0,q0,q1),f"z>={z0} price {q0}-{q1} edge>={m}")

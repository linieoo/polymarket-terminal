import numpy as np, pandas as pd, numba as nb
F=pd.read_pickle("F6.pkl").reset_index(drop=True)
st=F.start.values; z=F.zv.values; b1=F.b1p.values; a1=F.a1p.values; left=F.secs_left.values; up=F.up.values
@nb.njit
def exits(st,z,b1,a1,left,up,zs):
    n=len(st); out=np.full((n,2),np.nan)   # value per share of holding Up / Down from row i with the exit rule
    # go backwards within each window
    i=n-1
    vu=np.nan; vd=np.nan
    for i in range(n-1,-1,-1):
        last = i==n-1 or st[i+1]!=st[i]
        if last: vu=float(up[i]); vd=1.0-up[i]
        out[i,0]=vu; out[i,1]=vd     # value if entered at row i (exit decisions from row i+1 on)
        # exit decision taken at row i for someone already holding: executed at row i+1's quote
        if not last and left[i]>2 and not np.isnan(z[i]):
            if z[i]<zs:
                q=b1[i+1]; q=0.0 if np.isnan(q) else q; vu=q-.05*q*(1-q)
            if -z[i]<zs:
                q=1-a1[i+1]; q=0.0 if np.isnan(q) else q; vd=q-.05*q*(1-q)
    return out
res={}
for zs in (-9,-.5,0,.5,1): 
    e=exits(st,z,b1,a1,left,up,zs); F[f"x{zs}"]=np.where(F.su>0,e[:,0],e[:,1])
F.to_pickle("F7.pkl")
def rule(z0,z1,lo,hi,a,b,fill="askd",extra=None):
    m=(F.z>=z0)&(F.z<z1)&(F.askd>=lo-1e-9)&(F.askd<=hi+1e-9)&F.secs_left.between(a,b)&F.agree
    if extra is not None: m&=extra
    return F[m].drop_duplicates("start")
def show(X,name):
    s=[f"{name} n={len(X)}"]
    for zs in (-9,-.5,0,.5,1):
        v=X[f"x{zs}"]; r=v/X.askd-1-.05*(1-X.askd)
        t=r.mean()/r.std()*np.sqrt(len(r)) if len(r)>2 else 0
        p1=r[X.per=="P1"]; p2=r[X.per=="P2"]
        s.append(f"[{zs}] {100*r.mean():+.2f}% t{t:+.1f} sd{100*r.std():.0f} (P1 {100*p1.mean():+.1f}, P2 {100*p2.mean():+.1f})")
    print(" ".join(s))
print("entry zone scan: exit rule in brackets (-9 = hold to the end)")
for (lo,hi) in ((.5,.65),(.65,.8),(.8,.9),(.9,.95),(.95,.99)):
    for (a,b) in ((20,60),(60,120),(120,200),(200,290)):
        for z0,z1 in ((0,.5),(.5,1),(1,1.5),(1.5,2),(2,9)):
            X=rule(z0,z1,lo,hi,a,b)
            if len(X)>=40: show(X,f"ask {lo}-{hi} {a}-{b}s z {z0}-{z1}")

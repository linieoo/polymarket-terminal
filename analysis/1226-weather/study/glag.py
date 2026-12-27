"""is the newest hourly run best alone, or is a mean of the last few better?  Regression of the day's result on the last six runs' forecasts, by time to go.  glag.py gv_X.pkl"""
from gbook import *
D=pd.read_pickle(ARG[1]); D["m"]=D.mu+D.sh; r=D.groupby(["si","di","kind","run"]).agg(m=("m","first"),h=("h","first"),D=("D","first"),M=("M","first"),y=("y","first")).reset_index().sort_values(["si","di","kind","run"]); g=r.groupby(["si","di","kind"])
for k in range(1,9): r[f"m{k}"]=g.m.shift(k)
r["dt"]=dt.date(2026,10,1); r["day"]=r.di
for kind in ("high","lowe"):
    for h0,h1 in ((-36,-24),(-24,-12),(-12,0),(0,6),(6,9),(9,12)):
        x=r[(r.kind==kind)&(r.h>=h0)&(r.h<h1)&r.m8.notna()&r.y.notna()]
        if len(x)<500: continue
        Y=(x.y-x.m).values; X=np.stack([(x[f"m{k}"]-x.m).values for k in range(1,9)],1); w=np.linalg.lstsq(X.T@X+np.eye(8)*30,X.T@Y,rcond=None)[0]; a=x.di.values%2==0; e=[]; 
        for tr in (a,~a): b=np.linalg.solve(X[tr].T@X[tr]+np.eye(8)*30,X[tr].T@Y[tr]); e.append(np.abs(Y[~tr]-X[~tr]@b).mean())
        s=lambda n:np.abs(x.y-(x.m+sum(x[f"m{k}"] for k in range(1,n)))/n).mean()
        print(f"{kind} {h0}..{h1}: {len(x)} runs, mean abs error newest {np.abs(Y).mean():.3f}, mean of last 2 {s(2):.3f}, 3 {s(3):.3f}, 4 {s(4):.3f}, 6 {s(6):.3f}, 8 {s(8):.3f}, fitted weights (other half) {np.mean(e):.3f} | newest {1-w.sum():.2f}, older {w.round(2).tolist()}")

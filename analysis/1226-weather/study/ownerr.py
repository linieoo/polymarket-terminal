"""our mix's own recent errors in the DAILY value, airport by airport: how much of the next error do they tell?"""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from mixfix import *
D["mos"]=D.base+D.fix; full=pd.read_pickle("day.pkl"); stn=np.array([str(s) for s in np.load("runs.npz")["st"]]); full["st"]=stn[full.si.values]; full["us"]=np.where(full.kind=="high",np.fmax(full.M,full.mu+full.sh),np.fmin(full.M,full.mu+full.sh)); full["e"]=full.D-full.us
print("days of our mix:",full.d.min(),full.d.max())
def ew(g,half,n0,lag=2):
    g=g.sort_values("d"); q=.5**(1/half); s=w=0.; last=None; buf=[]; out=[]
    for d,e in zip(g.d,g.e):
        if last is not None: k=(d-last).days; s*=q**k; w*=q**k
        last=d
        while buf and (d-buf[0][0]).days>=lag: _,x=buf.pop(0); s+=x; w+=1
        out.append(s/(w+n0)); 
        if np.isfinite(e): buf.append((d,np.clip(e,-6,6)))
    return pd.Series(out,index=g.index)
sel=full[full.h.isin([-24,-12,-6,0,3,6])].reset_index(drop=True).copy()
for half,n0 in ((4,2),(8,2),(15,2),(30,2),(30,5)): sel[f"w{half}_{n0}"]=sel.groupby(["st","kind","h"],group_keys=False).apply(lambda g:ew(g,half,n0),include_groups=False)
sel=sel[sel.d>=sel.d.min()+dt.timedelta(days=0)]; key=["st","d","kind","h"]; X=D.merge(sel[key+[c for c in sel if c.startswith("w")]],on=key,how="left"); X.to_pickle("ownerr.pkl")
for kd in ("lowe","high"):
    for h in (-24,-12,-6,0,3,6):
        g=X[(X.kind==kd)&(X.h==h)&X.us.notna()&X.w15_2.notna()]; g=g[g.d>=dt.date(2026,12,3)]; e=(g.D-g.us); print(kd,h,len(g),"plain %.3f"%e.abs().mean()," ".join(f"{c}: x1 {np.abs(e-g[c]).mean():.3f} (best x {ols(e.values,g[c].values)[0][0]:.2f})" for c in ("w4_2","w8_2","w15_2","w30_2","w30_5")),"| learned day-old %.3f"%np.abs(g.mos-g.D).mean(),"market %.3f / plain %.3f where it has one"%(np.abs(g[g.ok].mk-g[g.ok].D).mean(),e[g.ok].abs().mean()))

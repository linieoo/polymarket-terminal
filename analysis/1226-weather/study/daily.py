"""the mix's own recent error in the daily value, noted at the start of the day: how much of it counts at which hour?"""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from mixfix import ols
import pandas as pd, numpy as np, datetime as dt
D=pd.read_pickle("day.pkl").reset_index(drop=True); D["st"]=np.array([str(s) for s in np.load("runs.npz")["st"]])[D.si.values]; f=np.where(D.kind=="high",np.fmax(D.M,D.mu),np.fmin(D.M,D.mu)); D["e"]=D.D-f
Z=D[D.h==-1][["st","kind","d","e"]].sort_values("d"); out={}
def mem(half,n0):
    M={}
    for (s,k),g in Z.groupby(["st","kind"]):
        q=.5**(1/half); S=w=0.; last=None; buf=[]
        for d,e in zip(g.d,g.e):
            if last is not None: x=(d-last).days; S*=q**x; w*=q**x
            last=d
            while buf and (d-buf[0][0]).days>=2: _,x=buf.pop(0); S+=x; w+=1
            M[(s,k,d)]=S/(w+n0)
            if np.isfinite(e): buf.append((d,np.clip(e,-6,6)))
    return M
for half,n0 in ((12,4),(20,4),(40,4),(20,8)):
    M=mem(half,n0); D["m"]=[M.get(x,np.nan) for x in zip(D.st,D.kind,D.d)]; g=D[(D.d>=dt.date(2026,12,5))&D.m.notna()&D.e.notna()]; s=f"half {half}, n0 {n0}: "
    for k in ("high","lowe"):
        for a,b in ((-36,-24),(-24,-12),(-12,0),(0,4),(4,8),(8,12),(12,16)): x=g[(g.kind==k)&(g.h>=a)&(g.h<b)]; B,t=ols(x.e.values,x.m.values); s+=f"{k}{a}: x{B[0]:.2f} {x.e.abs().mean():.3f}->{(x.e-x.m).abs().mean():.3f} | "
    print(s)

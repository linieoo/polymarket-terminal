"""does the market follow Google's new runs, and when?  Regression of the market's mean temperature (recorded books, 17-26 December) on the change between two hourly runs.  greact.py gv_X.pkl"""
from gbook import *
import sim2
from gview import available
D=pd.read_pickle(ARG[1]); fits,names=pd.read_pickle(ARG[1].replace(".pkl","_fit.pkl")); D0,PM,Q,q=build(ARG[1]); t=np.load("wn3.npz")["t"]; av=available(t,0); D0=D0[["ev","kind","st","d","run","mu","sh","h","tau","a","M"]]; MIDC=np.array([[(a+b)/2 if a>-900 and b<900 else (b-1 if a<=-900 else a+1) for a,b,_ in e["b"]] if len(e["b"])==11 else [np.nan]*11 for e in E])
D0["m"]=D0.mu+D0.sh; g=D0[D0.d>=dt.date(2026,12,17)].sort_values(["ev","tau"]); r=g.groupby(["ev","run"]).agg(m=("m","first"),h=("h","first"),kind=("kind","first"),tau=("tau","first")).reset_index(); r["dm"]=r.groupby("ev").m.diff(); r=r[(r.groupby("ev").run.diff()>=1)&r.dm.notna()]; r["av"]=av[r.run.values]
def mean(ev,tt):
    b,a,has=sim2.quotes(ev,tt.astype("int64")); m=np.where(a-b>.3,b+(a-b)/4,(a+b)/2); s=m.sum(1); ok=has.all(1)&(s>.8)&(s<1.3); x=(m/s[:,None])**1.1; return np.where(ok,(x*MIDC[ev]).sum(1)/x.sum(1)/np.where(FU[ev],1.8,1),np.nan)
TM=[-60,-30,-15,0,5,10,15,20,30,45,60,90,120]; V=np.array([mean(r.ev.values,r.av.values+60*x) for x in TM]).T
for kind in ("high","lowe"):
    for h0,h1 in ((-36,-12),(-12,0),(0,8),(8,13)):
        k=(r.kind==kind).values&(r.h>=h0).values&(r.h<h1).values&np.isfinite(V).all(1)&(np.abs(r.dm.values)<3)
        if k.sum()<80: continue
        x=r.dm.values[k]; big=np.abs(x)>=.25; b=[float((x*(V[k,j]-V[k,TM.index(0)])).sum()/(x*x).sum()) for j in range(len(TM))]; gap=(r.m.values[k]-V[k,TM.index(0)]); 
        se=[float(np.sqrt((((V[k,j]-V[k,3])-b[j]*x)**2).mean()/(x*x).sum())) for j in range(len(TM))]
        print(f"{kind} {h0}..{h1}: {k.sum()} new runs, mean size of the change {np.abs(x).mean():.2f} C, the market's move per degree of change, from the arrival on: "+" ".join(f"{TM[j]:+d}m {b[j]:+.3f}" for j in range(len(TM)))+f" | se at 60 min {se[TM.index(60)]:.3f}")

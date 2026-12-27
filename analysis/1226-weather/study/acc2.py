"""our errors by week and region, highs and lows, at -18, -6 and 0 hours"""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from acc import *
DD=pd.read_pickle("day.pkl"); DD["st"]=np.array([str(s) for s in np.load("runs.npz")["st"]])[DD.si.values]
f=np.where(DD.kind=="high",np.fmax(DD.M,DD.mu+DD.sh),np.fmin(DD.M,DD.mu+DD.sh)); DD["e"]=f-DD.D; DD["wk"]=[(d-dt.date(2026,11,6)).days//7 for d in DD.d]
for k in ("high","lowe"):
    x=DD[(DD.kind==k)&DD.h.isin([-18,-6,0])]; print(k,"all airports, by week from 6 Nov: mean error, mean abs error"); print(x.groupby("wk").agg(d0=("d","min"),d1=("d","max"),bias=("e","mean"),mae=("e",lambda e:e.abs().mean()),n=("e","size"),sd=("sd","mean")).round(2).to_string())
    y=D[(D.kind==k)&D.ok&D.h.isin([-18,-6,0])].copy(); y["wk"]=[(d-dt.date(2026,11,6)).days//7 for d in y.d]; print(" on markets with prices: ours and the market's"); print(y.groupby("wk").agg(n=("e1","size"),us=("e1",lambda e:e.abs().mean()),mkt=("e2",lambda e:e.abs().mean()),bus=("e1","mean"),bm=("e2","mean")).round(2).to_string())

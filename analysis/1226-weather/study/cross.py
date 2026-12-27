"""does the exact market for the day's high tell us something about our mistake in the day's low (and the high of the day before)?"""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from acc import *
H=D[(D.kind=="high")&D.ok].copy(); H["x"]=H.mk-H.us; X=H.set_index(["st","d","h"]).x
DD=pd.read_pickle("day.pkl"); DD["st"]=np.array([str(s) for s in np.load("runs.npz")["st"]])[DD.si.values]; L=DD[(DD.kind=="lowe")&DD.h.isin([-30,-24,-18,-12,-6,0,3,6])].copy(); L["us"]=np.fmin(L.M,L.mu+L.sh); L["e"]=L.D-L.us
L["x"]=[X.get((s,d,h),np.nan) for s,d,h in zip(L.st,L.d,L.h)]
# high of the day before, seen at the same moment (its local hour is h+24)
H2=DD[(DD.kind=="high")].copy(); 
def prev(s,d,h): return X.get((s,d-dt.timedelta(days=1),h+24),np.nan)
L["xp"]=[prev(s,d,h) for s,d,h in zip(L.st,L.d,L.h)]
Lm=D[(D.kind=="lowe")&D.ok].set_index(["st","d","h"]).mk; L["mk"]=[Lm.get((s,d,h),np.nan) for s,d,h in zip(L.st,L.d,L.h)]; L["xl"]=L.mk-L.us
def ols(y,*c):
    A=np.column_stack(c); ok=np.isfinite(A).all(1)&np.isfinite(y); A,y=A[ok],y[ok]; b=np.linalg.lstsq(A,y,rcond=None)[0]; r=y-A@b; s=np.sqrt(np.diag(np.linalg.inv(A.T@A))*r.var()); return len(y),b,b/s,1-(r**2).sum()/(y**2).sum(),np.abs(y).mean(),np.abs(r).mean()
for h in (-30,-24,-18,-12,-6,0,3,6):
    g=L[L.h==h]; n,b,t,r2,m0,m1=ols(g.e.values,g.x.values); s=f"h {h:3d}: {n} days | slope on the high's surprise {b[0]:+.2f} (t {t[0]:.1f}), error {m0:.3f} -> {m1:.3f}"
    n,b,t,r2,m0,m1=ols(g.e.values,g.x.values,g.xl.values); s+=f" | with the low's own market, {n} days: high {b[0]:+.2f} (t {t[0]:.1f}), low {b[1]:+.2f} (t {t[1]:.1f}), error {m0:.3f} -> {m1:.3f}"; print(s)
g=L[L.h==-12]; print("by region of the airport, h -12:"); 
for r,x in g.groupby(g.st.map(REG)): n,b,t,_,m0,m1=ols(x.e.values,x.x.values); print("  ",r,n,round(b[0],2),"t",round(t[0],1),round(m0,2),"->",round(m1,2))

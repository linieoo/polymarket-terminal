"""what our chances add to the market's price (log score, weights of earlier days), several forecasts side by side.  gscore.py gv_a.pkl gv_b.pkl ..."""
from gbook import *
R={}
for f in ARG[1:]:
    D,PM,Q,q=build(f); P,W=pooled(D,PM,Q); a=score(D,PM,Q,P); R[f[3:-4]]=a
k=R[list(R)[0]].index; o=pd.DataFrame({n+x:a.reindex(k)[y] for n,a in R.items() for x,y in ((" gain","gain"),(" t","t"),(" 14Dec+","gain since 14 Dec"))}); o.insert(0,"market",R[list(R)[0]].market); print(o.round(1).to_string())

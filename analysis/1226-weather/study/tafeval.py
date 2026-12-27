"""the airports' own forecasts of the highest and lowest temperature against our mix and the market"""
import gzip,io,contextlib,sys
with contextlib.redirect_stdout(io.StringIO()): from acc import *
L=[json.loads(l) for l in gzip.open("/home/user/audit/d/weather1226/taf/taf.jsonl.gz","rt")]; rows=[]
for r in L:
    s=r["st"]
    if not r["t"] or s not in STZ if False else not r["t"]: continue
    iss=r["issued"]; ts=dt.datetime.fromisoformat(iss.replace("Z","+00:00")) if isinstance(iss,str) else dt.datetime.fromtimestamp(iss,dt.timezone.utc); ts=ts if ts.tzinfo else ts.replace(tzinfo=dt.timezone.utc)
    for k,v,t in r["t"]:
        if t: rows.append((s,"high" if k=="TX" else "lowe",v,t,ts.timestamp()))
F_=pd.DataFrame(rows,columns="st kind v t iss".split()).sort_values("iss"); print(len(L),"forecasts,",len(F_),"temperatures at",F_.st.nunique(),"airports")
DD=pd.read_pickle("day.pkl"); DD["st"]=np.array([str(s) for s in np.load("runs.npz")["st"]])[DD.si.values]; DD=DD[DD.st.isin(F_.st.unique())&(DD.d>=dt.date(2026,11,27))]; out=[]
G2={k:g for k,g in F_.groupby(["st","kind"])}
for h in (-12,-9,-6,-3,0,3,6):
    for r in DD[DD.h==h].itertuples(index=False):
        g=G2.get((r.st,r.kind)); 
        if g is None: continue
        x=g[(g.t>=r.a)&(g.t<r.a+86400)&(g.iss<=r.tau)]
        if len(x): z=x.iloc[-1]; ours=(max if r.kind=="high" else min)(r.mu+r.sh,r.M) if np.isfinite(r.M) else r.mu+r.sh; out.append((h,r.st,r.kind,r.d,z.v,(r.tau-z.iss)/3600,ours,r.D))
X=pd.DataFrame(out,columns="h st kind d taf age ours y".split()); X["taf_b"]=X.groupby(["h","st","kind"]).apply(lambda g:(g.taf-g.y).shift(2).ewm(halflife=8,min_periods=1).mean().fillna(0)*np.minimum(np.arange(len(g))/(np.arange(len(g))+4),1),include_groups=False).reset_index(level=[0,1,2],drop=True); X["tafc"]=X.taf-X.taf_b
for (k,h),g in X.groupby(["kind","h"]):
    if len(g)<40: continue
    a,b=(g.ours-g.y).values,(g.tafc-g.y).values; w=((a-b)*a).sum()/((a-b)**2).sum(); print(k,h,len(g),"days | ours",round(np.abs(a).mean(),2),"TAF",round(np.abs(g.taf-g.y).mean(),2),"corrected",round(np.abs(b).mean(),2),"corr",round(np.corrcoef(a,b)[0,1],2),"| best weight of the TAF",round(w,2),"-> error",round(np.abs(a+w*(b-a)).mean(),2),"| age",round(g.age.mean(),1),"h")
X.to_pickle("taf.pkl")

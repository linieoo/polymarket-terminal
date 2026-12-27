"""does Kalshi know better?  its hourly prices -> mean and spread of the day's extreme (deg F), moved by the station's usual difference to Polymarket's reports,
next to Polymarket's own mean and ours.  kalshi.py -> kalshi.pkl"""
import io,contextlib,gzip,json,glob,re
with contextlib.redirect_stdout(io.StringIO()): from acc import *
from scipy.stats import norm
DIR="/home/user/audit/d/weather1226/kalshi/"
# city words in the series' title or rules -> the airport Polymarket uses there
CITY=[("Miami","KMIA"),("Austin","KAUS"),("Denver","KDEN"),("Los Angeles","KLAX"),("New York|NYC","KLGA"),("Chicago","KORD"),("Houston","KHOU"),("Dallas","KDAL"),("Seattle","KSEA"),("San Francisco","KSFO"),("Atlanta","KATL")]
rows=[]; MU=np.arange(-25,115,.25); SD=np.array([.35,.5,.7,1,1.4,1.9,2.5,3.3,4.3,6.,8.])
G=(MU[:,None]+0*SD[None]).ravel(); S=(0*MU[:,None]+SD[None]).ravel()
for f in sorted(glob.glob(DIR+"events-*.jsonl.gz")):
    ser=f.split("events-")[1][:-9]; L=[json.loads(l) for l in gzip.open(f,"rt")]; rules=" ".join(str(x) for x in (L[0].get("rules") or [])); kind="lowe" if "LOW" in ser else "high"; s=next((b for a,b in CITY if re.search(a,rules)),None)
    print(ser,kind,s,len(L),"|",rules[:230].replace("\n"," "))
    if not s: continue
    for r in L:
        d=dt.date.fromisoformat(r["d"]); m=r["m"]; e=[]
        for x in m:
            lo=x["lo"]; hi=x["hi"]; k=x["k"] or ""
            if k.startswith("less"): a,b=-np.inf,hi-.5
            elif k.startswith("greater"): a,b=lo+.5,np.inf
            else: a,b=lo-.5,hi+.5
            e.append((a,b))
        val=next((x["val"] for x in m if x["val"] not in (None,"")),None)
        try: val=float(re.sub(r"[^0-9.\-]","",str(val)))
        except ValueError: val=np.nan
        win=[i for i,x in enumerate(m) if x["res"]=="yes"]; e=np.array(e,float); C=[{c[0]:c for c in x["c"]} for x in m]; T=sorted({t for c in C for t in c}); lastq=np.full((len(m),2),np.nan)
        a0=dt.datetime(d.year,d.month,d.day,tzinfo=ZoneInfo(ZN[s]) if "ZN" in globals() else dt.timezone.utc).timestamp() if False else None
        for t in T:
            for i,c in enumerate(C):
                if t in c: lastq[i]=[np.nan if c[t][1] is None else c[t][1],np.nan if c[t][2] is None else c[t][2]]
            rows.append((ser,s,kind,d,t,val,win[0] if len(win)==1 else -1,e.copy(),lastq.copy(),sum(c[t][4] for c in C if t in c)))
K=pd.DataFrame(rows,columns="ser st kind d t val win e q vol".split()); print(len(K),"hours,",K.groupby(["ser","d"]).ngroups,"events")
def fit(e,q):
    b,a=np.nan_to_num(q[:,0]),np.where(np.isfinite(q[:,1]),q[:,1],1.); m=np.where(a-b>.3,b+.02,(a+b)/2); s=m.sum()
    if not .6<s<1.7: return np.nan,np.nan,s
    m=m/s; P=norm.cdf((e[:,1][None]-G[:,None])/S[:,None])-norm.cdf((e[:,0][None]-G[:,None])/S[:,None]); L=(m[None]*np.log(np.maximum(P,1e-4))).sum(1); i=int(np.argmax(L)); return G[i],S[i],s
Z=[fit(e,q) for e,q in zip(K.e,K.q)]; K["mu"],K["sd"],K["sum"]=[np.array(x) for x in zip(*Z)]; K.drop(columns=["e","q"]).to_pickle("kalshi_h.pkl"); print("fitted",K.mu.notna().mean().round(2))

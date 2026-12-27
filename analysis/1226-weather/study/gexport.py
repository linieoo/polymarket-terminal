"""the numbers of the bots for Google's forecast alone, fitted on everything: "google" in temps.json, the model's errors (errors.json) and the airports' habits (habits.json) to start from.
gexport.py RUNS.npz OUTDIR TEMPS.json [last day, e.g. 2026-12-16]"""
import sys; ARGS=sys.argv; sys.argv=["x"]
import gview; from gview import *; from gview import _stage1
import json, os
fn,out,temps=ARGS[1:4]; os.makedirs(out,exist_ok=True); gview.MS,gview.SP=MS,SP=make(fn,"alone",120); t=MS[-1].t; DAY=dt.date.fromisoformat(ARGS[4]) if len(ARGS)>4 else dt.date(2026,12,26); last=(DAY-dt.date(2026,10,1)).days; CUTT=dt.datetime(DAY.year,DAY.month,DAY.day,tzinfo=dt.timezone.utc).timestamp()+30*3600
days=[d for d in (dt.date(2026,10,1)+dt.timedelta(days=i) for i in range(last+1)) if dt.datetime(d.year,d.month,d.day,tzinfo=dt.timezone.utc).timestamp()>=t.min()+2*86400]; S=[i for i,s in enumerate(st) if s in G and np.isfinite(MS[-1].T[:,i]).any()]
with Pool(4) as p: parts=[x for x in p.map(_stage1,[(i,days) for i in S]) if x is not None]
si,di,h,rx,rn,X,P,Y,left,up,sp=(np.concatenate(x) for x in zip(*parts)); R=pd.DataFrame(dict(si=si,di=di,h=h,rx=rx,rn=rn)); o=fit_all(R,X,P,Y,left,up,sp,np.ones(len(R),bool),["google"],"alone"); rest={}
for k,n in (("high","high"),("lowe","low")): sh,cf=o[k]; rest[n]={"shift":[round(float(x),3) for x in sh],"sd":[round(float(x),3) for x in cf[:,0]+.8*cf[:,1]]}
num={"echo":[round(float(x),3) for x in o["f"]],"rest":rest,"pool":{"high":[[0,.34,1.,-.17],[13,.34,.93,-.16],[99,.29,1.08,-.13]],"low":[[0,.4,1.08,.06],[13,.42,.85,.35],[99,.25,1.05,.45]]}}
J=json.load(open(temps)); J["google"]=num; json.dump(J,open(out+"/temps.json","w"),indent=1); print("echo",num["echo"],"high sd",[rest["high"]["sd"][i] for i in (0,12,24,36,44,48)],"shift",[rest["high"]["shift"][i] for i in (0,12,24,36,44,48)],"low sd",[rest["low"]["sd"][i] for i in (0,12,24,36,44,48)],"shift",[rest["low"]["shift"][i] for i in (0,12,24,36,44,48)])
# errors by hour of the clock as the bots keep them: from the runs of 0 and 12 UTC, hours 12 to 23
q=.5**(1/15.); off={}; T=MS[-1].T; learned=0
for i in np.argsort(t):
    if t[i]%43200 or t[i]+24.5*3600>min(t.max()+8*3600,CUTT): continue
    for s_ in S:
        c=off.setdefault(st[s_],[[0.,0.] for _ in range(24)])
        for k in range(12,24):
            j=(t[i]-T00)//3600+k; x=c[(t[i]//3600+k)%24]; x[0]*=q; x[1]*=q; y=O[s_,j] if 0<=j<NT else np.nan; f=T[i,s_,k]
            if np.isfinite(y) and np.isfinite(f): x[0]+=float(y-f); x[1]+=1
    learned=int(t[i])
json.dump({"learned":{"wn3":learned},"off":{"wn3":{s:[[round(a,3),round(b,3)] for a,b in x] for s,x in off.items()}}},open(out+"/errors_wn3.json","w"),separators=(",",":")); print("errors learned up to",dt.datetime.fromtimestamp(learned,dt.timezone.utc),"mean size",round(float(np.mean([abs(a/(b+4)) for x in off.values() for a,b in x])),2))
# habits: what is left at every airport, by six hours to go
half=12.; q=.5**(1/half); sums={}; r=np.arange(len(R))
q_=dict(X=X,P=P,left=left,tm=None); W=o["W"]; e0,e3=(np.nan_to_num(P[:,0,k]) for k in (0,1)); f=o["f"]; echo=PH(up,f[:3])*e0[:,None]+PH(up,[f[3],f[4],f[2]])*e3[:,None]; c2=np.where(left,X[:,0]+echo,np.nan); some=np.isfinite(c2).any(1); hh=R.h.values+36
for k,n,fx,y in (("high","high",np.nanmax,R.rx.values),("lowe","low",np.nanmin,R.rn.values)):
    mu=np.where(some,fx(np.where(some[:,None],c2,0),1),np.nan)+np.array(rest[n]["shift"])[hh]; sd=np.maximum(np.array(rest[n]["sd"])[hh],.12); D=pd.DataFrame(dict(si=R.si,di=R.di,b=hh//6,e=np.clip(y-mu,-6,6),z=np.minimum(((y-mu)/sd)**2,16))).dropna(); g=D.groupby(["si","di","b"])[["e","z"]].mean().reset_index()
    for s_,x in g.groupby("si"):
        tab=np.zeros((10,3)); byday={d:y_ for d,y_ in x.groupby("di")}
        for d in range(x.di.min(),x.di.max()+1):
            tab*=q; y_=byday.get(d)
            if y_ is not None: b=y_.b.values.astype(int); tab[b,0]+=y_.e.values; tab[b,1]+=1; tab[b,2]+=y_.z.values
        sums[f"{st[s_]} {n}"]=[[round(float(v),4) for v in c] for c in tab]
json.dump({"noted":0,"sums":sums,"said":{}},open(out+"/habits.json","w"),separators=(",",":")); a=np.array([[c[0]/(c[1]+4) for c in x] for k,x in sums.items() if "high" in k]); print("habits",len(sums),"mean size of the shift, highs",np.abs(a).mean(0).round(2).tolist(),"days",R.di.max())

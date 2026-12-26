"""is the bot's view of a day the study's?"""
from replay import *
num=json.load(open("/tmp/tn/temps.json")); D=pd.read_pickle("ctab.pkl"); rows=[]
def note(p,t):
    for slug,r in p.events.items():
        h=(t-r[0].start)/3600
        if -36<=h<=22 and abs(h-round(h))<.01:
            v=p.outlook.view(r[0],t)
            if v: rows.append((r[0].station,r[0].high,r[0].start,round(h),v.mean,v.sd,v.seen))
u=lambda *a:int(dt.datetime(*a,tzinfo=dt.timezone.utc).timestamp())
t0=time.time(); p,w,out=play([temps.TempBot.make("w1",to_h=22,edge_min=.05)],u(2026,12,25,0),u(2026,12,25,12),step=3600,numbers=num,errors="/tmp/tn/errors.json",every=note); print(round(time.time()-t0),"s for 12 looks,",len(rows),"views")
V=pd.DataFrame(rows,columns="st high a h mean sd seen".split()); V.to_pickle("views.pkl")
import day; pred,o=day.step(np.ones(len(day.R),bool),np.ones(len(day.R),bool)); R=day.R.copy(); R["st"]=np.array(day.st)[R.si.values]
for k,hi in (("high",True),("lowe",False)):
    R["mu"],R["sg"]=pred[k]; x=V[V.high==hi].merge(R[["st","a","h","mu","sg","M","m"]],on=["st","a","h"]); e=x["mean"]-x.mu; s=x.sd-x.sg; M=x.M if hi else x.m; print(k,len(x),"views | mean: average difference %.3f, mean abs %.3f, worst %.2f | sd: mean abs %.3f worst %.2f"%(e.mean(),e.abs().mean(),e.abs().max(),s.abs().mean(),s.abs().max()),"| extreme so far differs in",int((np.nan_to_num(x.seen.astype(float)/10,nan=-99).round(1)!=np.nan_to_num(M,nan=-99).round(1)).sum())); print(x.assign(e=e).sort_values("e",key=abs).tail(4)[["st","h","mean","mu","sd","sg","seen","M","m"]].to_string())
print([json.loads(l) for l in open(out/"telemetry.jsonl") if '"fill"' in l][:1])
R=day.R.copy(); R["st"]=np.array(day.st)[R.si.values]; V=V.merge(R[["st","a","h","tl","vl","tau"]],on=["st","a","h"])
w.now=u(2026,12,25,11); x=V[(V.st=="KAUS")&(V.h==20)&V.high]; print(x.to_string()); G=day.G["KAUS"]; k=np.searchsorted(G[0],x.tau.values[0]); print("study's reports",[(iso(t),v) for t,v in zip(G[0][k-6:k],G[1][k-6:k])]); T=p.reports.temps["KAUS"]; print("bot's",[(iso(t),T[t]) for t in sorted(T)][-8:]); print("raw",[(iso(r[1]),r[2],r[5],r[6][:60]) for _,r in w.metar if r[0]=="KAUS" and x.tau.values[0]-5*3600<r[1]<x.tau.values[0]+900])

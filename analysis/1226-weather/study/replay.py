"""the bots' real code on the recorded days: books (best offers, the size assumed), reports when the public feed got them, forecasts when they could be read"""
import re, gzip, glob, urllib.parse, tempfile, shutil, logging
from base import *
sys.path.insert(0,"/home/user/polymarket-terminal/src")
from polysim import temps
from runs import MOD, SHORT, AVAIL
import sim2
logging.getLogger("polysim.temps").setLevel(logging.ERROR)
iso=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")
class World:
    def __init__(self,now,sizes=(150.,40.)):
        self.now=now; self.sizes=sizes; meta=pd.read_pickle("meta.pkl"); self.meta=meta.set_index("ev"); first=sim2.B.groupby("ev").t.min(); self.ev={}; self.tok={}; self.res={}
        for i,l in enumerate(Z("wx-events.jsonl.zst").splitlines()):
            if b"december-1" not in l[:400] and b"december-2" not in l[:400] and b"december-3" not in l[:400]: continue
            e=json.loads(l); 
            if i not in first.index or i not in self.meta.index: continue
            for m in e["markets"]: m["closed"]=False; m["outcomes"]='["Yes", "No"]'; m["feesEnabled"]=True; m["feeSchedule"]={"rate":.01}; m.setdefault("conditionId",m["slug"])
            self.ev[i]=(first[i],e); w=self.meta.w[i]
            for j,m in enumerate(e["markets"]):
                ids=m["clobTokenIds"]; ids=json.loads(ids) if isinstance(ids,str) else ids
                for y,t in enumerate(ids): self.tok[str(t)]=(i,j,y==0); self.res[str(t)]=(self.meta.t1[i]+7200,None if not np.isfinite(w) else (int(w)==j)==(y==0),m["slug"])
        M=[json.loads(l) for l in Z("wx-metar.jsonl.zst").splitlines()]; M=[(dt.datetime.fromisoformat(r[2].replace("Z","+00:00")).timestamp() if r[2] else r[1]+420,r) for r in M]; self.metar=sorted(M,key=lambda x:x[0]); self.mt=np.array([x[0] for x in self.metar])
        self.runs={int(dt.datetime.strptime(f.split("run-")[1][:10],"%Y%m%d%H").replace(tzinfo=dt.timezone.utc).timestamp()):f for f in glob.glob(RAW+"runs/run-*.json.gz")}; self.cache={}
    def clock(self): return self.now
    def sleep(self,s): pass
    def run(self,r):
        if r not in self.cache: self.cache={k:v for k,v in self.cache.items() if k>r-200000}; self.cache[r]=json.loads(gzip.open(self.runs[r]).read())
        return self.cache[r]
    def get(self,url,body=None):
        if "gamma" in url: return [e for t,e in self.ev.values() if t<=self.now and self.meta.t1.get([k for k in [0]][0] if False else e["_i"],0)>self.now] if "offset=0" in url else []
        if url.endswith("/books"):
            out=[]; I=[(b["token_id"],*self.tok[b["token_id"]]) for b in body]; ev=np.array([x[1] for x in I]); u,inv=np.unique(ev,return_inverse=True); b,a,ok=sim2.quotes(u,np.full(len(u),int(self.now)))
            for (t,e,m,y),k in zip(I,inv):
                bid,ask=float(b[k,m]),float(a[k,m]); bid,ask=(bid,ask) if y else (1-ask,1-bid); s=self.sizes[0 if self.meta.kind[e]=="high" else 1]; out.append({"asset_id":t,"bids":[{"price":round(bid,3),"size":s}] if bid>.0005 and ok[k,m] else [],"asks":[{"price":round(ask,3),"size":s}] if ask<.9995 and ok[k,m] else []})
            return out
        if "aviationweather" in url:
            ids=set(re.search(r"ids=([A-Z,]+)",url)[1].split(",")); h=float(re.search(r"hours=(\d+)",url)[1]); i,j=np.searchsorted(self.mt,[self.now-h*3600-3600,self.now],side="right"); return [{"icaoId":r[0],"obsTime":r[1],"rawOb":r[6],"metarType":r[5]} for _,r in self.metar[i:j] if r[0] in ids and r[1]>=self.now-h*3600]
        if "meta.json" in url:
            n=re.search(r"/data/(.+)/static",url)[1]; k=[k for k,x in temps.MODELS.items() if x.news==n][0]
            if k=="google": raise OSError("no past runs")
            r=max(r for r in self.runs if r+AVAIL[SHORT.index(k)]*3600<=self.now); return {"last_run_initialisation_time":r}
        q=urllib.parse.parse_qs(url.split("?")[1]); m=q["models"][0]; lat=[float(x) for x in q["latitude"][0].split(",")]; S={v[2]:s for s,v in temps.STATIONS.items()}
        if "run" in q: r=int(dt.datetime.fromisoformat(q["run"][0]).replace(tzinfo=dt.timezone.utc).timestamp())
        else: r=max(r for r in self.runs if r+AVAIL[SHORT.index("nbm")]*3600<=self.now)
        d=self.run(r)["models"].get(m,{}); return [{"hourly":{"time":[iso(r+3600*i) for i in range(84)],"temperature_2m":[None if v is None else v/10 for v in d.get(S[a],[None]*84)]}} for a in lat]
def play(bots,start,end,step=900,numbers=None,errors=None,every=None,keep=None,sizes=(150.,40.),w=None):
    out=temps.Path(keep or tempfile.mkdtemp()); w=w or World(start,sizes); w.now=start
    for i,(t,e) in w.ev.items(): e["_i"]=i
    if errors: (out/"runs").mkdir(parents=True,exist_ok=True); shutil.copy(errors,out/"runs/errors.json")
    p=temps.TempPaper(out,bots,get=w.get,clock=w.clock,sleep=w.sleep,numbers=numbers,results=lambda due:{t:(w.res[t][2],bool(w.res[t][1]),0) for t in due if w.res[t][1] is not None and w.res[t][0]<=w.now}); t=start
    while t<end:
        w.now=t; p.look()
        if every: every(p,t)
        t+=step
    return p,w,out

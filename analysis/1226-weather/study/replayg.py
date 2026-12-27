"""the bots' real code on the recorded days with Google's hourly runs as they came in.  replayg.py [step s] [first day] [last day] < temps.env   (needs wn3.npz, late.csv, out/temps.json, out/errorsg.json)"""
import os, contextlib
from replay import *
import gruns
class Google:
    def __init__(self,fn="wn3.npz",late="late.csv"):
        self.T,self.t,_,self.st=gruns.load(fn); L=pd.read_csv(late).set_index("start")["last"]; d=np.where(self.t%21600==0,7.75,7.2)*3600; self.av=np.array([L.get(int(r),0) or r+x for r,x in zip(self.t,d)])+90; self.done=set()      # 90 s: our look every minute and the reading
    def put(self,p,now):
        for i in np.where((self.av<=now)&(self.t>now-54*3600))[0]:
            if i in self.done: continue
            self.done.add(i); f=p.weather.path("wn3",int(self.t[i])); n=84 if self.t[i]%21600==0 else 49; f.write_bytes(gzip.compress(json.dumps({s:[None if not np.isfinite(v) else round(float(v),2) for v in self.T[i,0,j,:n]] for j,s in enumerate(self.st) if s in temps.STATIONS}).encode())); os.utime(f,(self.av[i],self.av[i]))
def result(bots,out,first,last):
    """money by bot from the telemetry: fills and settlements; what is still open counts at its last price"""
    rows=[json.loads(l) for l in open(out/"telemetry.jsonl")]; meta_=pd.read_pickle("meta.pkl").set_index("ev"); F=[r for r in rows if r["type"]=="fill"]; S=[r for r in rows if r["type"]=="settlement"]; return F,S
if __name__=="__main__":
    a=sys.argv; first,last=(dt.datetime.fromisoformat(x).replace(tzinfo=dt.timezone.utc).timestamp() for x in a[1:3]); step=int(a[3]); args=open(a[4]).read().split(); nums=a[5]; keep=a[6]; from polysim.desk import read_args
    _,bots=read_args(args,"x","x",temps.TempBot.make); os.makedirs(keep+"/runs",exist_ok=True); E=json.load(open(nums+"/errors_wn3.json")); base_=json.load(open(a[7])) if len(a)>7 else {"learned":{},"off":{}}; base_["learned"]|=E["learned"]; base_["off"]|=E["off"]; json.dump(base_,open(keep+"/runs/errors.json","w")); shutil.copy(nums+"/habits.json",keep+"/runs/habits.json"); g=Google(); t0=time.time() if "time" in globals() else 0
    p,w,out=play(bots,first,last,step,numbers=json.load(open(nums+"/temps.json")),every=lambda p,t:g.put(p,t+step),keep=keep); print("done",out)

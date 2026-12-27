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

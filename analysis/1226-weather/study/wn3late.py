"""when did Google really put each run into its store?  The time each run's first and last piece was written, for one airport's part of the map.  Runs on the server in /root/google-venv.
wn3late.py KEYFILE SINCE(YYYY-MM-DD) OUT.csv"""
import sys, csv, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import numpy as np, obstore, zarr
from polysim import weathernext as wn
key,since,out=sys.argv[1:4]; place=wn.google(key); s=wn.Store(place,threads=8); a=s.group[wn.FIELD+"_mean"]; print("codecs:",a.metadata.codecs); la,lo=s.points["KLGA"]; t0=int(dt.datetime.fromisoformat(since).replace(tzinfo=dt.timezone.utc).timestamp()); runs=s.runs(t0,t0+400*86400); base=f"{wn.GROUP}/{wn.FIELD}_mean/"
def one(r):
    i=int(np.searchsorted(s.starts,r)); x=[]
    for k in range(-(-min(runs[r],360)//48)):
        try: m=obstore.head(place.store,base+a.metadata.encode_chunk_key((i,k,la//405,lo//360))); x.append((m["last_modified"].timestamp(),m["size"]))
        except Exception as e: k or print(r,type(e).__name__,str(e)[:120])
    return [r,runs[r],*(round(v) for v in (min(q[0] for q in x),max(q[0] for q in x),x[0][1]))] if x else [r,runs[r],0,0,0]
with ThreadPoolExecutor(8) as p: L=list(p.map(one,sorted(runs)))
csv.writer(open(out,"w")).writerows([["start","reach","first","last","bytes"],*L]); h=np.array([(x[2]-x[0])/3600 for x in L if x[2]]); m=np.array([x[0]%21600==0 for x in L if x[2]])
for n,g in (("main",m),("others",~m)): print(n,g.sum(),"runs, hours after their start: 5% 50% 95% max",np.round(np.percentile(h[g],[5,50,95,100]),2) if g.any() else "")

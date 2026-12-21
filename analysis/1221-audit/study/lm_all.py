import sys, time; sys.path.insert(0,"/home/user/audit/work")
import glob, os, pickle, numpy as np, pandas as pd
import tapes, fair01, lockmk
from mkr import per, run, f_lock
a,b=int(sys.argv[1]),int(sys.argv[2]); t0=time.time()
ps=sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst"))[a::b]; W={}
for p in ps:
    for slug,x in tapes.windows("5m",os.path.basename(p)).items():
        s=int(slug.rsplit("-",1)[1])
        if s in fair01.O5.index and len(x[0]) and x[0][-1]>=(s+290)*1000 and x[0][0]<=(s+5)*1000: W[s]=x
out={}
for nm,z0,zc,lo,hi,mi in (("lock bids z2/1 5-240",2,1,5,240,200),("lock bids z2/1.5 5-240",2,1.5,5,240,200),("lock bids z2/0.5 5-240",2,.5,5,240,200),("lock bids z1.75/1 5-240",1.75,1,5,240,200),("lock bids z2.5/1 5-240",2.5,1,5,240,200)):
    out[nm]=run(W,f_lock(z0,zc,lo,hi),lat_new=45,lat_can=45,h=.0075,h_cancel=0,nlev=1,size=50,max_inv=mi,lo=10,hi=990,xd=-1)
pickle.dump(out,open(f"/tmp/lm_{a}.pkl","wb")); print(a,len(W),"windows",round(time.time()-t0,1),"s")

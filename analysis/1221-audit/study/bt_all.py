import sys, time; sys.path.insert(0,"/home/user/audit/work")
import glob, os, pickle, numpy as np, pandas as pd
import bandtape as bt, tapes, fair01
from mkr import per
a,b=int(sys.argv[1]),int(sys.argv[2]); t0=time.time()
ps=sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst"))[a::b]; W={}
for p in ps:   # hours are not neighbours, so each file stands alone
    for slug,x in tapes.windows("5m",os.path.basename(p)).items():
        s=int(slug.rsplit("-",1)[1])
        if s in fair01.O5.index and len(x[0]) and x[0][-1]>=(s+290)*1000 and x[0][0]<=(s+5)*1000: W[s]=x
out={"n":{s:per(s) for s in W}}
for nm,bd,lo,hi,ex,usd,wt in (("g1 z2 .90-.99 20-120 sell at once",bt.G1,20,120,-.5,50.,0),("g1 z2 .90-.99 20-120 wait 3s",bt.G1,20,120,-.5,50.,3000),("g1 z2 10-240 wait 3s (g2)",bt.G1,10,240,-.5,50.,3000),
  ("bands 20-120 hold",bt.BANDS,20,120,-99.,50.,0),("bands 20-120 sell at once",bt.BANDS,20,120,-.5,50.,0),("bands 20-120 wait 3s",bt.BANDS,20,120,-.5,50.,3000),
  ("bands 10-240 hold",bt.BANDS,10,240,-99.,50.,0),("bands 10-240 sell at once",bt.BANDS,10,240,-.5,50.,0),("bands 10-240 wait 3s",bt.BANDS,10,240,-.5,50.,3000),("bands 10-240 wait 5s",bt.BANDS,10,240,-.5,50.,5000),
  ("z1.75 .90-.98 20-240 wait 3s (g3)",((.8999,.98,1.75),),20,240,-.5,50.,3000),("z1.5 .70-.90 20-240 wait 3s (g4)",((.6999,.90,1.5),),20,240,-.5,50.,3000),
  ("bands 20-120 wait 3s $250",bt.BANDS,20,120,-.5,250.,3000),("bands 10-240 wait 3s $250",bt.BANDS,10,240,-.5,250.,3000),("bands 10-240 wait 3s $1000",bt.BANDS,10,240,-.5,1000.,3000)):
    out[nm]=bt.run(W,bd,lo,hi,exitz=ex,usd=usd,wait=wt)
pickle.dump(out,open(f"/tmp/bt_{a}.pkl","wb")); print(a,len(W),"windows",round(time.time()-t0,1),"s")

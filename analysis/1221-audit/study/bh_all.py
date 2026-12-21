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
GB=((.7999,.98,1.75),)
for nm,bd,lo,hi,h,usd in [(f"{n} hold {h/1000:g}s",b_,l_,h_,h,50.) for n,b_,l_,h_ in (("g1 20-120",bt.G1,20,120),("g2 10-240",bt.G1,10,240),("g5 20-120",bt.BANDS,20,120),("g6 10-240",bt.BANDS,10,240)) for h in (0,1000,2000,3000,5000)]+[("g5 hold 2s $250",bt.BANDS,20,120,2000,250.),("g6 hold 2s $250",bt.BANDS,10,240,2000,250.),("g6 hold 2s $1000",bt.BANDS,10,240,2000,1000.)]:
    out[nm]=bt.run(W,bd,lo,hi,exitz=-.5,usd=usd,wait=3000,hold=h)
pickle.dump(out,open(f"/tmp/bh_{a}.pkl","wb")); print(a,len(W),"windows",round(time.time()-t0,1),"s")

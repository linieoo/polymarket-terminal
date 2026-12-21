import sys, time; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import glob, os, pickle, numpy as np, pandas as pd
import bandtape as bt, tapes, fair01
from mkr import per
from polysim.strategy.bots import us_open
a,b=int(sys.argv[1]),int(sys.argv[2]); t0=time.time()
ps=sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst"))[a::b]; W={}
for p in ps:
    for slug,x in tapes.windows("5m",os.path.basename(p)).items():
        s=int(slug.rsplit("-",1)[1])
        if s in fair01.O5.index and len(x[0]) and x[0][-1]>=(s+290)*1000 and x[0][0]<=(s+5)*1000: W[s]=x
out={"n":{s:per(s) for s in W}}; WU={s:v for s,v in W.items() if not us_open(s)}
B98=((.7999,.95,1.5),(.95,.98,1.75))
for nm,w,bd,lo,hi,h,usd in (("g1",W,bt.G1,20,120,0,50.),("g1 no US open",WU,bt.G1,20,120,0,50.),("g2 no US open",WU,bt.G1,10,240,0,50.),("g5",W,bt.BANDS,20,120,0,50.),("g5 no US open",WU,bt.BANDS,20,120,0,50.),("g6",W,bt.BANDS,10,240,0,50.),("g6 no US open",WU,bt.BANDS,10,240,0,50.),("g6 no US open, 3 s",WU,bt.BANDS,10,240,3000,50.),
  ("to 98c",W,B98,10,240,0,50.),("to 98c no US open",WU,B98,10,240,0,50.),("to 98c no US open, 3 s",WU,B98,10,240,3000,50.),("to 98c no US open, 3 s, 20-240",WU,B98,20,240,3000,50.),("to 98c no US open, 3 s $250",WU,B98,10,240,3000,250.),("to 98c no US open, 3 s $1000",WU,B98,10,240,3000,1000.),("g6 no US open $250",WU,bt.BANDS,10,240,0,250.),("g6 no US open $1000",WU,bt.BANDS,10,240,0,1000.)):
    out[nm]=bt.run(w,bd,lo,hi,exitz=-.5,usd=usd,wait=3000,hold=h)
pickle.dump(out,open(f"/tmp/bu_{a}.pkl","wb")); print(a,len(W),"windows",round(time.time()-t0,1),"s")

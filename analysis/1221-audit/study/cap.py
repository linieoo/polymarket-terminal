"""What the report needs: buys an hour, days, dollars; g8 with the stop as deployed (z exit 3 s or bid <= .5) by day"""
import sys,time; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import glob, os, pickle, numpy as np, pandas as pd
import fair01; fair01.v3=np.maximum(fair01.v3,(4e-5)**2)
import bandtape as bt, tapes
from polysim.strategy.bots import us_open
a,b=int(sys.argv[1]),int(sys.argv[2]); W={}
for p in sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst"))[a::b]:
    if "20261215-13" in p: continue
    for slug,x in tapes.windows("5m",os.path.basename(p)).items():
        s=int(slug.rsplit("-",1)[1])
        if s in fair01.O5.index and len(x[0]) and x[0][-1]>=(s+290)*1000 and x[0][0]<=(s+5)*1000 and not us_open(s): W[s]=x
B98=((.7999,.95,1.5),(.95,.98,1.75)); out={"n":list(W)}
for nm,u in (("g9 $50",50.),("g9 $250",250.),("g9 $1000",1000.)): out[nm]=bt.run(W,B98,10,240,exitz=-.5,wait=3000,stop=.5,swait=0,usd=u)
out["g8 $50"]=bt.run(W,B98,10,240,exitz=-.5,wait=3000,usd=50.)
pickle.dump(out,open(f"/tmp/cap_{a}.pkl","wb"))

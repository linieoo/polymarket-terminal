"""The deployed safe bots (floor 4e-5, no US open) replayed on every tape; one pickle per tape so new tapes add on"""
import sys, time; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import glob, os, pickle, numpy as np
import fair01; fair01.v3=np.maximum(fair01.v3,(4e-5)**2)
import bandtape as bt, tapes
from mkr import per
from polysim.strategy.bots import us_open
a,b=int(sys.argv[1]),int(sys.argv[2]); t0=time.time(); os.makedirs("/tmp/fin",exist_ok=True)
B98=((.7999,.95,1.5),(.95,.98,1.75)); done=0
ps=[p for p in sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst")) if not os.path.exists("/tmp/fin/"+os.path.basename(p)[5:-4]+".pkl")][a::b]
for p in ps:
    W={}
    for slug,x in tapes.windows("5m",os.path.basename(p)).items():
        s=int(slug.rsplit("-",1)[1])
        if s in fair01.O5.index and len(x[0]) and x[0][-1]>=(s+290)*1000 and x[0][0]<=(s+5)*1000: W[s]=x
    WU={s:v for s,v in W.items() if not us_open(s)}; out={"n":{s:(per(s),us_open(s)) for s in W}}
    for nm,w,bd,lo,hi,h,usd in (("g1",WU,bt.G1,20,120,0,50.),("g2",WU,bt.G1,10,240,0,50.),("g6",WU,bt.BANDS,10,240,0,50.),("g8",WU,B98,10,240,0,50.),("g8b",WU,B98,10,240,0,250.),("g7",WU,B98,10,240,3000,50.),("g8 US open too",W,B98,10,240,0,50.),("g8 $1000",WU,B98,10,240,0,1000.)):
        out[nm]=bt.run(w,bd,lo,hi,exitz=-.5,usd=usd,wait=3000,hold=h)
    pickle.dump(out,open("/tmp/fin/"+os.path.basename(p)[5:-4]+".pkl","wb")); done+=1
print(a,done,"tapes",round(time.time()-t0,1),"s")

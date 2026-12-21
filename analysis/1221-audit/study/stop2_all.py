import sys, time; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import glob, os, pickle, numpy as np
import fair01; fair01.v3=np.maximum(fair01.v3,(4e-5)**2)
import bandtape as bt, tapes
from polysim.strategy.bots import us_open
a,b=int(sys.argv[1]),int(sys.argv[2]); t0=time.time(); W={}
for p in sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst"))[a::b]:
    for slug,x in tapes.windows("5m",os.path.basename(p)).items():
        s=int(slug.rsplit("-",1)[1])
        if s in fair01.O5.index and len(x[0]) and x[0][-1]>=(s+290)*1000 and x[0][0]<=(s+5)*1000: W[s]=x
WU={s:v for s,v in W.items() if not us_open(s)}; B98=((.7999,.95,1.5),(.95,.98,1.75)); WIDE=((.7999,.98,1.25),); W15=((.7999,.99,1.5),); out={"n":len(W)}
for rn,w,bd in (("g8",WU,B98),("g6",WU,bt.BANDS),("z1.5",W,W15),("wide",W,WIDE)):
    out[rn+" z-0.5 3000"]=bt.run(w,bd,10,240,exitz=-.5,wait=3000)
    for st in (.45,.5,.55,.6):
        for sw in (0,200,500): out[f"{rn} bid<={st} {sw}ms"]=bt.run(w,bd,10,240,exitz=-50.,wait=0,stop=st,swait=sw)
        out[f"{rn} bid<={st} 0ms or z"]=bt.run(w,bd,10,240,exitz=-.5,wait=3000,stop=st,swait=0)
    out[f"{rn} $1000 bid<=.5"]=bt.run(w,bd,10,240,exitz=-50.,wait=0,stop=.5,swait=0,usd=1000.); out[f"{rn} $1000 z"]=bt.run(w,bd,10,240,exitz=-.5,wait=3000,usd=1000.)
pickle.dump(out,open(f"/tmp/stop2_{a}.pkl","wb")); print(a,round(time.time()-t0,1),"s")

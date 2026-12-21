"""Would a stop on the market price (our side's bid falls to X) save more than it costs? All tapes, exact delay, real depth"""
import sys, time; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/home/user/polymarket-terminal/src")
import glob, os, pickle, numpy as np
import fair01; fair01.v3=np.maximum(fair01.v3,(4e-5)**2)
import bandtape as bt, tapes
from mkr import per
from polysim.strategy.bots import us_open
a,b=int(sys.argv[1]),int(sys.argv[2]); t0=time.time(); W={}
for p in sorted(glob.glob("/home/user/audit/d/audit3/tape-*.zst"))[a::b]:
    for slug,x in tapes.windows("5m",os.path.basename(p)).items():
        s=int(slug.rsplit("-",1)[1])
        if s in fair01.O5.index and len(x[0]) and x[0][-1]>=(s+290)*1000 and x[0][0]<=(s+5)*1000: W[s]=x
WU={s:v for s,v in W.items() if not us_open(s)}; B98=((.7999,.95,1.5),(.95,.98,1.75)); WIDE=((.7999,.98,1.25),); out={"n":len(W),"nu":len(WU)}
for rn,w,bd in (("g8",WU,B98),("wide",W,WIDE)):
    out[rn+" hold"]=bt.run(w,bd,10,240)
    for ez,wt in ((-.5,3000),(0.,1000),(.5,1000)): out[f"{rn} z{ez} {wt}"]=bt.run(w,bd,10,240,exitz=ez,wait=wt)
    for st in (.3,.4,.5,.6,.7): 
        for sw in (0,1000,3000): out[f"{rn} bid<={st} {sw}ms"]=bt.run(w,bd,10,240,exitz=-50.,wait=0,stop=st,swait=sw)
pickle.dump(out,open(f"/tmp/stop_{a}.pkl","wb")); print(a,len(W),round(time.time()-t0,1),"s")

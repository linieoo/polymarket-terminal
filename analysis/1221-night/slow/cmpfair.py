import sys,time; sys.path[:0]=["/home/user/audit/slow","/home/user/polymarket-terminal/src"]; import numpy as np, fair; from polysim.slowfair import SlowFair
F=fair.Fair("BTCUSDT"); rng=np.random.default_rng(1); bad=0; D=[]
for now in (1797300000+17,1797411111,1797650000+44,1797771234):
    i=int((now-F.t0)//60); s=SlowFair("btc"); t0=time.time()
    for k in range(i-43201-30,i): s.add(int(F.ts[k]),float(np.exp(F.c[k])))
    t1=time.time(); S=float(np.exp(F.lp[i]))
    for h in (7,33,90,200,500,1300,2500,8000,15000,30000):
        T=now+h*60+13
        for d in (-.05,-.02,-.004,.003,.015,.06):
            K=S*np.exp(d); a=s.p_above(now,T,K,S); b=float(F.above(np.array([now]),np.array([T]),K,np.array([S]))[0]); c=s.p_touch(now,T,K,d>0,S); e=float(F.touch(np.array([now]),np.array([T]),K,d>0,np.array([S]))[0]); D.append((abs(a-b),abs(c-e)))
    print("history",round(t1-t0,2),"s; 60 prices",round(1e3*(time.time()-t1),1),"ms (both versions)")
D=np.array(D); print("largest difference: above %.4f touch %.4f, mean %.5f %.5f"%(D[:,0].max(),D[:,1].max(),D[:,0].mean(),D[:,1].mean()))

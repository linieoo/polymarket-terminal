"""Our fair price for every market in the recorded books of the night (slowbooks, once a minute), price 1 s old.  -> sb/books.pkl {slug: (row, array[t,S,f,bid,bid$,ask,ask$])}"""
import sys, os, glob, json, gzip, time, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import volm; X="/home/user/audit/d/bin1mx"; J=json.load(gzip.open("/home/user/audit/d/hist2/bin1s-now.json.gz","rt")); day=lambda d:int(pd.Timestamp(d,tz="UTC").timestamp()); PX={}
def bars(p,t0):
    n=len(p)//60; q=p[:n*60].reshape(n,60); return np.c_[t0+60.*np.arange(n),q[:,0],q.max(1),q.min(1),q[:,-1]]
for sym,fol in (("BTCUSDT","bin1s"),("ETHUSDT","bin1s_eth")):
    for f in glob.glob(f"/home/user/audit/d/bin1m/{sym}-*.npy"):
        if "2026-12-21" in f or "2026-12-22" in f: continue
        g=f"{X}/{os.path.basename(f)}"
        if not os.path.exists(g): os.symlink(f,g)
    a=np.load(f"/home/user/audit/d/{fol}/2026-12-21.npy").astype(float); c=np.array([np.nan if v is None else v for v in J[sym]["close"]],float); c=pd.Series(c).ffill().values; k=day("2026-12-22")-J[sym]["from"]; np.save(f"{X}/{sym}-2026-12-21.npy",bars(a,day("2026-12-21"))); np.save(f"{X}/{sym}-2026-12-22.npy",bars(c[k:],day("2026-12-22"))); PX[sym]=(day("2026-12-21"),np.r_[a,c[k:]])
volm.D=X; import fair, slowlib as s, slowall
M=s.markets(closed=False); B=pd.concat([pd.read_csv(f,usecols=["ts","market","outcome","bid","bid_size","ask","ask_size"]) for f in sorted(glob.glob("/home/user/audit/sb/slowbooks/books-*.csv.gz"))]); B=B[B.market.isin(M.index)&B.outcome.isin(["Yes","Up"])]; print(B.market.nunique(),"markets in both,",B.outcome.unique()); out={}; flipped=[]
for coin,sym in (("btc","BTCUSDT"),("eth","ETHUSDT")):
    t0=time.time(); F=fair.Fair(sym); s0,px=PX[sym]; R=M[M.coin==coin]
    for m,g in B[B.market.isin(R.index)].groupby("market"):
        r=R.loc[m]; g=g.sort_values("ts"); t=g.ts.values.astype(float); S=px[np.clip((t-1-s0).astype(int)-1,0,len(px)-1)]; k=(t<r["T"]-60)&(t-s0<len(px)); 
        if k.sum()<30 or r.kind not in("above","between","hit"): continue
        try: p=slowall.value(F,r,t[k]-1,S[k],r["T"])
        except Exception as e: print(m,e); continue
        q=g[["bid","bid_size","ask","ask_size"]].values[k].astype(float)
        if g.outcome.iloc[0]=="No": q=np.c_[1-q[:,2],q[:,3],1-q[:,0],q[:,1]]; flipped.append(m)
        e=1e-3; dl=(slowall.value(F,r,t[k]-1,S[k]*(1+e),r["T"])-slowall.value(F,r,t[k]-1,S[k]*(1-e),r["T"]))/(2*e); out[m]=(dict(kind=r.kind,coin=coin,T=r["T"],lo=r.lo,hi=r.hi,up=bool(r.up),event=r.event),np.c_[t[k],S[k],p,q[:,0],q[:,0]*q[:,1],q[:,2],q[:,2]*q[:,3],dl])
    print(coin,len(out),round(time.time()-t0,1),"s, minutes to",pd.to_datetime(F.ts[-1],unit="s"))
pickle.dump(out,open("/home/user/audit/sb/books.pkl","wb")); print(len(flipped),'markets listed No first'); import collections; print(collections.Counter(v[0]["kind"] for v in out.values()))

"""rest2.py with the hedge booked at the coin's price right AFTER the trade (a resting order can only be hedged once it is filled).  rest3.py [CENTS ...]"""
import sys, pickle; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
import rest2; from rest2 import fills,out,line
rd=pd.read_pickle; g=lambda f,i:rd(f)[i]
def with_jump(A,f0,f1): A=A.copy(); j=np.asarray(f0)-np.asarray(f1); A["hret"]=A.hret+j; A["j"]=j; return A
def five(f,i): L=pickle.load(open(f,"rb")); return with_jump(L[i],L[0].f.values,L[1].f.values)
def ext(A,l):
    L=rd(l); assert len(L)==len(A) and (L.ts.values==A.ts.values).all() and np.allclose(L.q.values,A.q.values); return with_jump(A,L.f0.values,L.f1.values)
def noon():
    B=rd("B3h.pkl"); o=[]
    for c in ("btc","eth"): o.append(ext(B[B.coin==c],f"l01-noon-{c}.pkl"))
    return pd.concat(o)
def data(i=1):
    k={1:0,3:1}[i]
    return {"BTC strikes":lambda:five("hs-btc.pkl",i),"ETH strikes":lambda:five("hs-eth.pkl",i),"noon new (2 s)":noon,"noon BTC Sep-Oct":lambda:five("oos-n-btc.pkl",i),"noon ETH Sep-Oct":lambda:five("oos-n-eth.pkl",i),"noon SOL":lambda:five("oos-n-sol.pkl",i),"BTC hourly new":lambda:five("hc.pkl",i),"BTC hourly old":lambda:five("oos-h-btc.pkl",i),"ETH hourly old":lambda:five("oos-h-eth.pkl",i),"SOL hourly new":lambda:ext(g("win-u-sol.pkl",k),"l01-u-sol.pkl"),"BTC 4h old":lambda:ext(g("win-f-btc.pkl",k),"l01-f-btc.pkl"),"ETH daily":lambda:ext(g("win-d-eth.pkl",k),"l01-d-eth.pkl"),"SOL 15m":lambda:ext(g("w15b-sol.pkl",k),"l01-15m-sol.pkl"),"XRP 15m":lambda:ext(g("w15b-xrp.pkl",k),"l01-15m-xrp.pkl")}
if __name__=="__main__":
    ms=[float(x)/100 for x in sys.argv[2:]] or [.05,.07]; age=int(sys.argv[1]) if len(sys.argv)>1 else 1; only=None
    for nm,L in data(age).items():
        try: A=L()
        except Exception as e: print(nm,repr(e)[:100]); continue
        l0=1.5 if "15m" in nm else 4; days=(A["T"].max()-A["T"].min())/86400+1
        for m in ms:
            P=fills(A,m,l0)
            if len(P)<20: continue
            print(f"{nm:17s} {100*m:.0f}c held {line(P,*out(A,P,'held'),days)} | at fair {line(P,*out(A,P,'taker'),days)[23:]} | limit fair {line(P,*out(A,P,'limit'),days)[23:]} | +3c {line(P,*out(A,P,'limit',.03),days)[23:]}",flush=True)

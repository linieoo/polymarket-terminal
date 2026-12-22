"""Bargains by how the coin moved in the last seconds, towards or away from the side we buy.  mom.py"""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, pickle, slowall, warnings; warnings.filterwarnings("ignore")
slowall.START="2026-08-31"; rd=pd.read_pickle; hc=pickle.load(open("hc.pkl","rb"))
def idx(x,i): return x[i] if isinstance(x,(list,tuple)) else x
S={"BTC 1h old":("btc",lambda i:rd("oos-h-btc.pkl")[i]),"BTC 1h new":("btc",lambda i:hc[i]),"ETH 1h old":("eth",lambda i:rd("oos-h-eth.pkl")[i]),"ETH 1h new":("eth",lambda i:rd("w4-1h-eth.pkl")),"BTC 4h old":("btc",lambda i:idx(rd("win-f-btc.pkl"),1)),"BTC strikes":("btc",lambda i:rd("hs-btc.pkl")[i]),"ETH strikes":("eth",lambda i:rd("hs-eth.pkl")[i])}
XS={}
for nm,(coin,get) in S.items():
    X=XS.setdefault(coin,slowall.Spot(coin)); A=get(1 if "strikes" not in nm else 2); g=A[(A.edge>=.04)&(A.q>=.3)&(A.q<=.95)&(A.left>=4)].copy(); g["u"]=np.minimum(g.q*g["size"],50); g["r"]=(g.ret-.9*(g.ret-g.hret))/g.q; s=np.where(g.yes,1,-1); t=g.ts.values
    for w in (30,300):
        g["mv"]=s*1e4*np.log(X(t-1)/X(t-1-w)); k=(8,3) if w==30 else (20,8); b=pd.cut(g.mv,[-999,-k[0],-k[1],0,k[1],k[0],999]); o=[]
        for c,d in g.groupby(b,observed=True):
            e=(d.r*d.u).groupby(d["T"]).sum(); m=(d.r*d.u).sum()/d.u.sum(); z=((d.r-m)*d.u).groupby(d["T"]).sum(); o.append(f"{c.left:.0f}..{c.right:.0f}: {100*m:+.1f}% (t {m*d.u.sum()/np.sqrt((z**2).sum()):+.1f}, {100*d.u.sum()/g.u.sum():.0f}%)")
        print(f"{nm:12s} {w:3d} s | "+" | ".join(o),flush=True)

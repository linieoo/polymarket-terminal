"""One line from 17 September to 20 December: every slow and hourly rule together. Prices 3 s old, sold at fair, at most CAP dollars a buy and never more than the real taker got.  port2.py [CAP ...]"""
import sys, os; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, pickle, warnings; warnings.filterwarnings("ignore")
from port import trades,H,N,F,K
rd=lambda f:pd.read_pickle(f)
U=lambda s:pd.Timestamp(s).timestamp()
def allsets():
    g=lambda f,i:rd(f)[i] if os.path.exists(f) else None; hc=pickle.load(open("hc.pkl","rb"))
    L=[("hourly windows","BTC",g("oos-h-btc.pkl",3),1.,H),("hourly windows","BTC",hc[3],1.,H),("hourly windows","ETH",g("oos-h-eth.pkl",3),1.,H),("hourly windows","ETH",rd("w4-1h-eth.pkl"),1.,H),("hourly windows","SOL",g("win-h-sol.pkl",1),1.,H),("hourly windows","SOL",g("win-u-sol.pkl",1),1.,H),("hourly windows","XRP",g("win-h-xrp.pkl",1),1.,H),("hourly windows","XRP",g("win-u-xrp.pkl",1),1.,H),
       ("4-hour windows","BTC",g("win-f-btc.pkl",1),2.,F),("4-hour windows","BTC",g("win-F-btc.pkl",1) if os.path.exists("win-F-btc.pkl") else rd("w4-4h-btc.pkl"),2.,F),("noon strikes","BTC",g("oos-n-btc.pkl",3),2.,N),("noon strikes","ETH",g("oos-n-eth.pkl",3),2.,N),("noon strikes","B3",rd("B3h.pkl"),2.,N),("noon strikes","SOL",g("oos-n-sol.pkl",3),2.,N),("noon strikes","XRP",g("oos-n-xrp.pkl",3),2.,N),("daily windows","BTC",g("win-d-btc.pkl",1),2.,{**N,"q1":.9}),("daily windows","ETH",g("win-d-eth.pkl",1),2.,{**N,"q1":.9}),("hourly strikes","BTC",g("hs-btc.pkl",3),1.,K),("hourly strikes","ETH",g("hs-eth.pkl",3),1.,K)]
    out=[]
    for kind,c,A,minl,k in L:
        if A is None or len(A)==0: continue
        r=trades(A,minl,**k)
        if len(r)<5: continue
        y=r.pnl/r.q; x=r.h/r.q; b=np.linalg.lstsq(np.c_[np.ones(len(x)),x].astype(float),y.astype(float),rcond=None)[0][1]; out.append(pd.DataFrame(dict(ts=r.ts,hold=r.hold,avail=r.avail,q=r.q,y=y,free=y-b*x,kind=kind,coin=c,market=r.market,edge=r.edge)))
    P=pd.concat(out,ignore_index=True); return P[(P.ts>=U("2026-09-17"))&(P.ts<U("2026-12-21"))].drop_duplicates(["market","ts","q"])
if __name__=="__main__":
    P=allsets(); P["d"]=pd.to_datetime(P.ts,unit="s").dt.floor("D"); P.to_pickle("port2.pkl"); days=(U("2026-12-21")-U("2026-09-17"))/86400
    for cap in [float(x) for x in sys.argv[1:]] or [20.,50.]:
        P["u"]=np.minimum(P.avail,cap); P["p"]=P.u*P.y; P["f"]=P.u*P.free; D=P.groupby("d").p.sum(); cs=D.cumsum(); print(f"== up to ${cap:.0f}: {len(P)} buys in {days:.0f} days, ${P.u.sum()/days:.0f} a day, direction-free ${P.f.sum()/days:+.0f} ({100*P.f.sum()/P.u.sum():+.1f}%), raw ${D.sum()/days:+.0f} a day, total {D.sum():.0f}, sd {D.std():.0f}, days up {100*(D>0).mean():.0f}%, worst {D.min():.0f}, deepest fall {(cs-cs.cummax()).min():.0f}, weeks up {(D.resample('W').sum()>0).sum()} of {len(D.resample('W').sum())}")
        print("   by kind",{k:f"${v.f.sum()/((v.ts.max()-v.ts.min())/86400):+.0f}/day, {100*v.f.sum()/v.u.sum():+.1f}% ({len(v)})" for k,v in P.groupby("kind")}); print("   by month",{str(k):f"${v.p.sum()/v.d.nunique():+.0f}/day" for k,v in P.groupby(P.d.dt.strftime('%b'),sort=False)})

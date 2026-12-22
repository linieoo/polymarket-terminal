"""Where does buying against the last taker pay? cutopp.py 'OPTIONS' """
import sys, json, calm2, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
from concurrent.futures import ProcessPoolExecutor
days=calm2.days
if __name__=="__main__":
    o=json.loads(sys.argv[1]); R=[]
    with ProcessPoolExecutor(4) as ex:
        for late in (0,1):
            for r in ex.map(calm2.one,[(c,{**o,"late":late}) for c in ("btc","eth","sol","xrp")]): z=pd.DataFrame(r[4],columns=["kind","coin","market","ts","T","left","q","gap","nn","m5","m10","m30","usd","pl"]); z["mode"]="late" if late else "signal"; R.append(z)
    O=pd.concat(R); O["day"]=pd.to_datetime(O["T"],unit="s").dt.floor("D"); O["h"]=pd.to_datetime(O.ts,unit="s",utc=True).dt.tz_convert("America/New_York").dt.hour; O.to_pickle("cutopp.pkl")
    def show(name,key,D=O):
        print(f"== {name}")
        for k,x in D.groupby(key,observed=True):
            u=[]
            for m in ("signal","late"):
                z=x[x["mode"]==m]; g=z.groupby("day").pl.sum().reindex(days,fill_value=0.); r=g["2026-11-18":]; t=g.mean()/g.std()*95**.5 if g.std()>0 else 0; u.append(f"{len(z)/95:6.1f}/day ${z.usd.sum()/95:5.0f} {g.mean():+6.1f} (t {t:+5.1f}) {100*z.pl.sum()/max(z.usd.sum(),1):+5.1f}% since 18 Nov {r.mean():+6.1f}")
            print(f"{str(k):34s} | "+" | ".join(u))
    print(O.groupby("mode")[["usd","pl"]].sum()/95)
    O["kc"]=O.kind+" "+O.coin; show("market","kc")
    B=[-9,-.03,-.01,-.003,.003,.01,.03,.06,9]
    for w in ("m5","m10","m30"): O["b"]=pd.cut(O[w],B); show(f"the coin s last {w[1:]} s in our direction, $ of price","b",O[O.kind!="noon"])
    O["b"]=pd.cut(O.nn,[0,1,3,6,11,21,51,101,1e9],right=False); show("trades in the last 5 minutes","b")
    O["b"]=pd.cut(O.gap,[0,.02,.025,.03,.04,.05,.07,.1,1],right=False); show("gap","b")
    O["b"]=pd.cut(O.q,[.15,.3,.4,.5,.6,.7,.8,.9,.96],right=False); show("price","b")
    O["b"]=pd.cut(O.left,[0,6,8,12,20,30,45,60,120,180],right=False)
    for k in ("hourly windows","hourly strikes","4-hour windows","noon"): show(k+", minutes left","b",O[O.kind==k])

import pandas as pd, numpy as np, warnings; warnings.filterwarnings("ignore")
O=pd.concat([pd.read_pickle(f"cutby-{c}.pkl") for c in ("btc","eth","sol","xrp")]); d=pd.to_datetime(O.ts,unit="s",utc=True).dt.tz_convert("America/New_York"); O["h"]=d.dt.hour; O["wd"]=d.dt.dayofweek; O["day"]=pd.to_datetime(O["T"],unit="s").dt.floor("D")
days=pd.date_range("2026-09-17","2026-12-20"); late=O["mode"]=="late"
def show(name,key,D=O):
    print(f"== {name}")
    for k,x in D.groupby(key,observed=True):
        o=[]
        for m in ("signal","late"):
            z=x[x["mode"]==m]; g=z.groupby("day").pl.sum().reindex(days,fill_value=0.); r=g["2026-11-18":]
            t=g.mean()/g.std()*95**.5 if g.std()>0 else 0; o.append(f"{len(z)/95:6.1f}/day ${z.usd.sum()/95:5.0f} {g.mean():+6.1f} (t {t:+5.1f}) {100*z.pl.sum()/max(z.usd.sum(),1):+5.1f}% since 18 Nov {r.mean():+6.1f}")
        print(f"{str(k):34s} | "+" | ".join(o))
O["left_b"]=pd.cut(O.left,[0,6,8,12,20,30,45,60,120,180],right=False); O["q_b"]=pd.cut(O.q,[.15,.3,.4,.5,.6,.7,.8,.9,.96],right=False); O["gap_b"]=pd.cut(O.gap,[0,.03,.04,.05,.07,.1,.15,1],right=False); O["base_b"]=pd.cut(O.base,[-1,-.05,-.02,-.005,.005,.02,.05,1])
O["nn_b"]=pd.cut(O.nn,[0,1,3,6,11,21,51,101,1e9],right=False)
show("trades in the market in the last 5 minutes","nn_b")
for k in ("hourly windows","hourly strikes","4-hour windows","noon"): show(k+": trades in the last 5 minutes","nn_b",O[O.kind==k])
print("\n#### gap by activity")
O["nn3"]=pd.cut(O.nn,[0,21,1e9],right=False,labels=["quiet (20 or fewer)","busy (over 20)"])
for k,x in O.groupby("nn3",observed=True): show(str(k)+", gap","gap_b",x)
O["gap2"]=pd.cut(O.gap,[0,.03,.04,.05,.07,1],right=False)
for k in ("hourly windows","4-hour windows"):
    for a,x in O[O.kind==k].groupby("nn3",observed=True): show(f"{k}, {a}, gap","gap2",x)

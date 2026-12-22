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
for k in O.kind.unique(): show(k+" by coin","coin",O[O.kind==k])
show("hourly windows, minutes left","left_b",O[O.kind=="hourly windows"]); show("hourly strikes, minutes left","left_b",O[O.kind=="hourly strikes"]); show("4-hour, minutes left","left_b",O[O.kind=="4-hour windows"]); show("noon + daily, minutes left","left_b",O[O.kind.isin(["noon","daily windows"])])
show("price","q_b"); show("gap","gap_b"); show("usual gap","base_b"); show("weekday (NY)","wd"); show("hour (NY)","h")

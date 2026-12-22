"""How big are Bitcoin's moves up to noon New York compared with the volatility model, by hours left; first and second year apart"""
import sys; sys.path.insert(0,"/home/user/audit/slow"); import numpy as np, pandas as pd, fair, datetime as dt; from zoneinfo import ZoneInfo
NY=ZoneInfo("America/New_York")
def ends(F,hour,wd=None):
    d0=dt.date.fromtimestamp(F.t0)+dt.timedelta(45); d1=dt.date.fromtimestamp(F.ts[-1]); out=[]
    while d0<=d1:
        if wd is None or (d0.weekday()<5)==wd: out.append(int(dt.datetime(d0.year,d0.month,d0.day,hour,0,tzinfo=NY).timestamp()))
        d0+=dt.timedelta(1)
    e=np.array(out); return e[e<=F.ts[-1]]
HR=(.25,.5,1,1.5,2,3,4,6,8,12,16,20,24,36,48,72,120)
def ratio(F,E,h):
    i=((E-h*3600-F.t0)//60).astype(int); V=F.var(i,np.full(len(i),h*60.)); y=(F.lp[i+int(h*60)]-F.lp[i])**2/V; return y
if __name__=="__main__":
    for sym in ("BTCUSDT","ETHUSDT"):
        F=fair.Fair(sym)
        for hour,nm in ((12,"noon NY"),(24 if 0 else 0,"midnight NY"),(6,"6 AM NY"),(18,"6 PM NY")):
            E=ends(F,hour); half=len(E)//2; r=[]
            for h in HR:
                y=ratio(F,E,h); c=np.minimum(y,16); f=lambda v:f"{v.mean():.2f}"; wk=np.array([dt.datetime.fromtimestamp(e,NY).weekday()<5 for e in E]); r.append((h,len(y),f(c),f"{c.std()/len(c)**.5:.2f}",f(c[:half]),f(c[half:]),f(c[wk]),f(c[~wk])))
            print(sym,nm); print(pd.DataFrame(r,columns=["hours left","days","variance real/model","se","year 1","year 2","weekdays","weekend"]).to_string(index=False))

"""Binance futures: last trade price of every second (from the daily aggTrades files on Binance's public bucket).  futget.py SYMBOL FIRST LAST -> d/futs/<SYMBOL>-<day>.npy (86400 closes, NaN where nothing traded)"""
import sys, io, zipfile, urllib.request, numpy as np, pandas as pd, os, concurrent.futures as cf
s,a,b=sys.argv[1:4]; D="/home/user/audit/d/futs/"
def one(d):
    fn=f"{D}{s}-{d:%Y%m%d}.npy"
    if os.path.exists(fn): return 0
    u=f"https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/futures/um/daily/aggTrades/{s}/{s}-aggTrades-{d:%Y-%m-%d}.zip"
    try: z=zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(u,timeout=60).read()))
    except Exception as e: print(s,d.date(),e); return 0
    x=pd.read_csv(z.open(z.namelist()[0]),usecols=["price","transact_time"],dtype={"price":float}); t=x.transact_time.values//1000-int(d.timestamp()); p=np.full(86400,np.nan); k=(t>=0)&(t<86400); p[t[k]]=x.price.values[k]; np.save(fn,p); return len(x)
with cf.ProcessPoolExecutor(int(sys.argv[4]) if len(sys.argv)>4 else 1) as ex: r=list(ex.map(one,pd.date_range(a,b)))
print(s,len(r),"days",sum(r),"trades")

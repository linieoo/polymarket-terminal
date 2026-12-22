"""Binance's option volatility index (BVOL, 30 days, per second) from the public bucket, one value per 10 minutes. bvolget.py BTC|ETH"""
import sys,io,zipfile,urllib.request,datetime as dt,concurrent.futures as cf,ssl,numpy as np,pandas as pd
C=sys.argv[1]; B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/option/daily/BVOLIndex"
def one(d):
    u=f"{B}/{C}BVOLUSDT/{C}BVOLUSDT-BVOLIndex-{d}.zip"
    for k in range(3):
        try:
            z=zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(u,timeout=30).read())); x=pd.read_csv(z.open(z.namelist()[0]),header=None,low_memory=False); break
        except Exception as e:
            if "404" in str(e): return None
    else: return None
    if isinstance(x.iloc[0,0],str) and not str(x.iloc[0,0]).isdigit(): x=x.iloc[1:]
    t=x[0].astype("int64").values; t=t//1000 if t[0]>1e14 else t; v=x[4].astype(float).values; b=t//600000; k=np.nonzero(np.r_[b[1:]!=b[:-1],True])[0]; return np.c_[b[k]*600+600,v[k]]
D=[dt.date(2024,12,1)+dt.timedelta(i) for i in range((dt.date(2026,12,21)-dt.date(2024,12,1)).days+1)]
with cf.ThreadPoolExecutor(12) as ex: R=[r for r in ex.map(one,D) if r is not None]
A=np.concatenate(R); np.save(f"/home/user/audit/bvol/{C}.npy",A); print(C,len(R),"days of",len(D),A.shape,dt.datetime.fromtimestamp(A[0,0],dt.timezone.utc),dt.datetime.fromtimestamp(A[-1,0],dt.timezone.utc),A[-1],np.percentile(A[:,1],[1,50,99]).round(1))

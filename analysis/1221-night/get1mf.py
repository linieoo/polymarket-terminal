"""Binance futures 1-minute candles of stocks, ETFs and metals into d/fut1m/SYM.npy: open time (s), open, high, low, close, volume.   get1mf.py SYM..."""
import io, sys, os, zipfile, urllib.request, urllib.error, datetime as dt, numpy as np
from concurrent.futures import ThreadPoolExecutor
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/futures/um"; out="/home/user/audit/d/fut1m"; os.makedirs(out,exist_ok=True)
def get(u):
    for i in range(4):
        try: b=urllib.request.urlopen(u,timeout=40).read()
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            continue
        except Exception: continue
        t=zipfile.ZipFile(io.BytesIO(b)); L=t.read(t.namelist()[0]).decode().splitlines()
        return np.array([[float(x) for x in l.split(",")[:6]] for l in L if l and l[0].isdigit()])
    print("failed",u); return None
def one(s):
    R=[]
    for m in range(1,12): R.append(get(f"{B}/monthly/klines/{s}/1m/{s}-1m-2026-{m:02d}.zip"))
    for d in range(1,21): R.append(get(f"{B}/daily/klines/{s}/1m/{s}-1m-2026-12-{d:02d}.zip"))
    R=[r for r in R if r is not None and len(r)]
    if not R: return s,0
    a=np.concatenate(R); a[:,0]=np.where(a[:,0]>1e14,a[:,0]/1e6,a[:,0]/1e3); a=a[np.unique(a[:,0],return_index=True)[1]]; np.save(f"{out}/{s}.npy",a); return s,len(a),dt.datetime.utcfromtimestamp(a[0,0]).isoformat(),dt.datetime.utcfromtimestamp(a[-1,0]).isoformat()
with ThreadPoolExecutor(8) as ex:
    for r in ex.map(one,sys.argv[1:]): print(*r,flush=True)

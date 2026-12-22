"""Binance's public 1-second candles (official S3 bucket), one float32 close per second, NaN where missing.   getsec.py SYMBOL OUTDIR FIRST LAST"""
import io, sys, os, zipfile, urllib.request, datetime as dt, numpy as np
from concurrent.futures import ThreadPoolExecutor
sym,out,a,b=sys.argv[1:5]; os.makedirs(out,exist_ok=True); a,b=dt.date.fromisoformat(a),dt.date.fromisoformat(b)
def one(k):
    d=(a+dt.timedelta(days=k)).isoformat(); p=f"{out}/{d}.npy"
    if os.path.exists(p): return d,"have"
    u=f"https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot/daily/klines/{sym}/1s/{sym}-1s-{d}.zip"; err=""
    for t in range(3):
        try: z=urllib.request.urlopen(u,timeout=40).read(); break
        except Exception as e: err=str(e)[:80]
    else: return d,err
    with zipfile.ZipFile(io.BytesIO(z)) as f: x=np.loadtxt(io.BytesIO(f.read(f.namelist()[0])),delimiter=",",usecols=(0,4),dtype=np.float64)
    t0=int(dt.datetime.fromisoformat(d+"T00:00:00+00:00").timestamp()); s=x[:,0]; s=(s/(1e6 if s[0]>1e14 else 1e3)).astype(np.int64)-t0; o=np.full(86400,np.nan,np.float32); m=(s>=0)&(s<86400); o[s[m]]=x[m,1]; np.save(p,o); return d,len(x)
with ThreadPoolExecutor(6) as ex: r=list(ex.map(one,range((b-a).days+1)))
print(sym,len(r),"days, bad:",[q for q in r if not isinstance(q[1],int) and q[1]!="have"])

"""Binance's public ETHUSDT 1-second candles (official S3 bucket), one float32 close per second, NaN where missing."""
import io, sys, zipfile, urllib.request, datetime as dt, numpy as np
from concurrent.futures import ThreadPoolExecutor
out="/home/user/audit/d/bin1s_eth"; end=dt.date(2026,12,20); n=int(sys.argv[1])
def one(k):
    d=(end-dt.timedelta(days=k)).isoformat(); p=f"{out}/{d}.npy"
    try:
        np.load(p); return d,"have"
    except Exception: pass
    u=f"https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot/daily/klines/ETHUSDT/1s/ETHUSDT-1s-{d}.zip"
    for t in range(3):
        try:
            b=urllib.request.urlopen(u,timeout=40).read(); break
        except Exception as e: err=str(e)[:80]
    else: return d,err
    with zipfile.ZipFile(io.BytesIO(b)) as z: x=np.loadtxt(io.BytesIO(z.read(z.namelist()[0])),delimiter=",",usecols=(0,4),dtype=np.float64)
    t0=int(dt.datetime.fromisoformat(d+"T00:00:00+00:00").timestamp()); s=x[:,0]; s=(s/(1e6 if s[0]>1e14 else 1e3)).astype(np.int64)-t0; a=np.full(86400,np.nan,np.float32); a[s[(s>=0)&(s<86400)]]=x[(s>=0)&(s<86400),1]; np.save(p,a); return d,len(x)
with ThreadPoolExecutor(8) as ex:
    r=list(ex.map(one,range(n)))
print(r[0],r[-1],"bad:",[q for q in r if not isinstance(q[1],int) and q[1]!="have"])

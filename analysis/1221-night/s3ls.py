"""First and last day of Binance futures 1-minute files per symbol: s3ls.py SYM..."""
import urllib.request, re, sys
from concurrent.futures import ThreadPoolExecutor
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
def ls(p):
    out=[]; m=""
    while True:
        x=urllib.request.urlopen(f"{B}?delimiter=/&prefix={p}"+(f"&marker={m}" if m else ""),timeout=30).read().decode(); c=re.findall(r"<Key>([^<]+)</Key>",x); out+=c
        if "<IsTruncated>true" not in x or not c: return out
        m=c[-1]
def one(s):
    try: d=sorted(set(re.findall(r"1m-(\d{4}-\d\d-\d\d)\.zip"," ".join(ls(f"data/futures/um/daily/klines/{s}/1m/")))))
    except Exception as e: return s,repr(e)[:60]
    return s,(d[0],d[-1],len(d)) if d else None
with ThreadPoolExecutor(12) as ex:
    for r in ex.map(one,sys.argv[1:]): print(*r)

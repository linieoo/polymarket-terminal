"""What shares left at the end of a market are worth: the real result where we know it, else the middle of the last book (at most 10c wide), else our price. Before 22 Dec 11:20 UTC the live-book tests used our own price of a minute before the end, which flatters: what is left is just what nobody wanted at our price."""
import gzip,json,glob,numpy as np
from tape import kind,end_of
def results(files=None):
    W={}
    for f in files or sorted(glob.glob("/home/user/audit/d/hist2/out/short-2026-12-22*.json.gz")+glob.glob("/home/user/audit/d/hist2/out/tonight-*.json.gz")+glob.glob("/home/user/audit/d/hist2/tonight-*.json.gz")+glob.glob("/home/user/audit/d/hist2/out/night-2026-12-22*.json.gz")):
        for m in json.load(gzip.open(f,"rt"))["markets"]:
            pr=json.loads(m["prices"]) if isinstance(m["prices"],str) else m["prices"]
            if m.get("closed") and pr and set(map(float,pr))=={0.,1.}: W[m["slug"]]=float(pr[0])
    R=[json.loads(l) for l in gzip.open("/home/user/audit/d/live/live-slow.jsonl.gz","rt")]; yes={r["slug"]:r["market_info"]["yes"] for r in R if r["type"]=="fill"}
    for r in R:
        if r["type"]=="settlement" and r["slug"] in yes: W[r["slug"]]=float(r["winner"]==(r["asset"]==yes[r["slug"]]))
    return W
def ends(M,how="result",W=None):
    """{slug: worth of a Yes share at the tape's end}. how: result | middle"""
    W=results() if W is None else W; E={}; n=dict(result=0,middle=0,fair=0)
    for k,A in M.items():
        ok=np.isfinite(A[:,3])&np.isfinite(A[:,5])&(A[:,3]>0)&(A[:,5]-A[:,3]<=.10); i=np.nonzero(ok)[0]; mid=(A[i[-1],3]+A[i[-1],5])/2 if len(i) and A[-1,0]-A[i[-1],0]<=90 else None
        over=A[-1,0]>=end_of(k)-200
        if how=="result" and over and k in W: E[k]=W[k]; n["result"]+=1
        elif mid is not None: E[k]=mid; n["middle"]+=1
        elif over and k in W: E[k]=W[k]; n["result"]+=1
        else: n["fair"]+=1
    return E,n

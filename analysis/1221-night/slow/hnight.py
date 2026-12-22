"""Was the h bots' night luck?  Every position in Bitcoin's 15-minute, hourly and 4-hour windows of the pushed paper runs, the coin's own move taken out.  hnight.py"""
import gzip,json,glob,re,collections,numpy as np,pandas as pd,a1night as N
from scipy.stats import norm as ND
K={m["slug"]:float(m["ptb"]) for m in N.Z["markets"] if m["coin"]=="btc" and m.get("ptb")}
LEN={"15m":900,"1h":3600,"4h":14400}
def walk(t0,start,end,k,step=5):
    """gain of an Up share per moment from t0 on: (times, running hedge)"""
    t=np.arange(int(t0),int(end),step); i=np.clip(t-N.g[0],0,len(N.g)-1); left=np.maximum(end-t-40,15); sd=np.array([N.vol(j) for j in i])*np.sqrt(left); d=np.log(N.S[i]/k)/sd; dl=ND.pdf(d)/sd*np.minimum(1,(end-t)/60); return t,np.r_[0,np.cumsum(dl[:-1]*np.diff(np.log(N.S[i])))]
R=[]
for f in sorted(glob.glob(N.D+"/live-2026*.jsonl.gz")):
    if "health" in f: continue
    F=collections.defaultdict(list); st={}; dec=collections.defaultdict(list)
    for l in gzip.open(f,"rt"):
        r=json.loads(l)
        if r["type"]=="fill": F[r["bot_id"],r["asset"]].append((r["ts"]/1000,1 if r["side"]=="BUY" else -1,r["price_u"]/1e6,r["size_u"]/1e6,float(r.get("fee") or 0)))
        elif r["type"]=="settlement": st[r["bot_id"],r["asset"]]=r["winner"]
        elif r["type"]=="decision" and r["action"]=="buy": dec[r["bot_id"]].append((r["ts"]/1000,r["window"],r["outcome"]))
    for (b,a),v in F.items():
        if b not in dec: continue
        t0=min(x[0] for x in v if x[1]>0); near=[x for x in dec[b] if -1<=t0-x[0]<5]
        if not near: continue
        _,w,o=near[-1]; m=re.match(r"btc-updown-(\w+)-(\d+)",w)
        if not m or m[1] not in LEN: continue
        start=int(m[2]); end=start+LEN[m[1]]; k=K.get(w)
        if k is None or end>N.g[-1] or t0<N.g[0]: continue
        held=sum(s*n for _,s,p,n,_ in v)
        if (b,a) not in st and held>.01: continue
        won=st.get((b,a),False); side=1 if o=="Up" else -1; plain=sum(-s*p*n-fe for _,s,p,n,fe in v)+(held if won else 0.); h=0.
        for t,s,p,n,_ in v: h+=side*s*n*walk(t,start,end,k)[1][-1]
        R.append((b,end,plain,plain-h,sum(p*n for _,s,p,n,_ in v if s>0),m[1]))
R=pd.DataFrame(R,columns=["bot","end","plain","free","put","kind"])
if __name__=="__main__":
    for b,d in sorted(R.groupby("bot"),key=lambda x:-x[1].plain.sum()): print(f"{b:6s} {d.end.nunique():3d} windows ${d.put.sum():6.0f}  plain {N.e(d,'plain')} | without direction {N.e(d,'free')}")
    print("all h ",len(R),"positions",N.e(R,'plain'),"|",N.e(R,'free'))

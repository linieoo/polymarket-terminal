"""90 days of exact Chainlink seconds: tape (spot), the official 60 s TWAP, the exchanges' nowcast -> cl90.npz"""
import glob, io, numpy as np, pandas as pd, zstandard, datetime as dt, time
t0=time.time(); D="/home/user/audit/d/"; S0=1790035200; S1=1797811200   # 22 Sep .. 21 Dec 00:00
def rd(tag):
    o=np.full(S1-S0,np.nan)
    for f in sorted(glob.glob(D+f"cl90/cl-btc-{tag}-*.csv.zst")):
        d=pd.read_csv(io.BytesIO(zstandard.ZstdDecompressor().stream_reader(open(f,"rb")).read())); s=d.time.values.astype(np.int64)-S0; k=(s>=0)&(s<len(o)); o[s[k]]=d.price.values[k]
    return o
cl,tw=rd("spot"),rd("twap_60s"); Z=np.load("/home/user/audit/work/px.npz"); s=int(Z["s0"])-S0; x=Z["tape"]; m=min(len(x),len(cl)-s); cl[s:s+m]=np.where(np.isnan(x[:m]),cl[s:s+m],x[:m])
print("missing seconds: spot",np.isnan(cl).mean().round(4),"twap",np.isnan(tw[:s]).mean().round(4))
fs=sorted(glob.glob(D+"bin1s/*.npy")); b0=int(dt.datetime.fromisoformat(fs[0][-14:-4]+"T00:00:00+00:00").timestamp()); b=np.concatenate([np.load(f) for f in fs]).astype(float); bn=np.full(S1-S0,np.nan); o=b0-S0; k=min(len(b),len(bn)-o); bn[o:o+k]=b[:k]
ff=lambda v,l:pd.Series(v).ffill(limit=l).values
clf,bnf=ff(cl,30),ff(bn,30); gap=pd.Series(clf-bnf).ewm(alpha=.05,ignore_na=True).mean().values      # gap known at the end of second s
np.savez(D+"cl90.npz",s0=S0,cl=clf,tw=tw,bn=bnf,gap=gap,cut=s)
own=(np.r_[0,np.cumsum(np.nan_to_num(clf))]); st=np.arange(600,s-600,300); me=(own[st-2]-own[st-62])/60; d=tw[st]-me; d=d[np.isfinite(d)]; print("official TWAP minus our own from the spot tape: mean %.3f sd %.3f |>3$| %.4f"%(d.mean(),d.std(),(abs(d)>3).mean()),"windows",len(d)); print(round(time.time()-t0,1),"s")

"""How old is the coin price our live bots go by? Compares the price in the 5-second tape with Binance's one-second closes: for each delay d the mean absolute difference, taking only rows whose time less d falls close to a full second (a close of second s is the price at s+1)."""
import gzip, json, numpy as np, tape
B=json.load(gzip.open("/home/user/audit/d/hist2/bin1s-now.json.gz")); R=[(t,sp) for t,sp,_ in tape.lines()]; S={"btc":"BTCUSDT","eth":"ETHUSDT","sol":"SOLUSDT","xrp":"XRPUSDT"}
print(len(R),"rows; seconds from",{k:(v["from"],len(v["close"])) for k,v in B.items()})
for c,sy in S.items():
    x=np.array([np.nan if v is None else float(v) for v in B[sy]["close"]]); s0=B[sy]["from"]; s0=s0//1000 if s0>1e12 else s0
    t=np.array([r[0] for r in R]); p=np.array([r[1].get(c) or np.nan for r in R],float); o=[]
    for d in np.arange(-.75,4.01,.25):
        u=t-d; near=np.abs(u-np.round(u))<=.125; i=(np.round(u)-1-s0).astype(int); k=near&(i>=1)&(i<len(x))&np.isfinite(p); y=x[i[k]]; e=np.abs(np.log(p[k]/y))*1e4; e=e[np.isfinite(e)]; o.append((d,len(e),e.mean() if len(e) else np.nan,(e<.02).mean() if len(e) else np.nan))
    print(c," ".join(f"{d:+.2f}s {m:.3f}bp/{100*q:.0f}%" for d,n,m,q in o),"| rows per delay",o[4][1],flush=True)

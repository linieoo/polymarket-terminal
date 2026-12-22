"""Which measure of the futures' lead makes our price of Bitcoin's 5- and 15-minute windows best (log loss against the result, every second of our recording)?"""
import books15 as b, numpy as np, pandas as pd, fix15, glob
X=fix15.hist.Fix if False else None
def leads(X,base):
    fs=sorted(glob.glob("/home/user/audit/d/futs/BTCUSDT-202612*.npy")); t0=int(pd.Timestamp(fs[0][-12:-4]).timestamp()); F=pd.Series(np.concatenate([np.load(f) for f in fs])).ffill().bfill().values; t=np.arange(t0,t0+len(F)); k=t<X.end-5; t=t[k]; d=np.log(F[k])-np.log(X(t)); cs=np.r_[0,np.cumsum(d)]; i=np.arange(len(d)); a=np.maximum(i-base,0); r=d-(cs[i]-cs[a])/np.maximum(i-a,1); r[:base]=0.; return t0,r
b.BETAS=(0.,)
for series in ("5m","15m"):
    F=b.load(series); st_=int(series[:-1])*60; G=fix15.Fix15("btc",cut="2026-12-10") if series=="15m" else fix15.Fix15("btc",cut="2026-12-10",step=300,lefts=[1.5,2,3,4,4.9]); X=G.X; A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); K=A(F.start.values); T=F.start.values+st_-40.; t=F.t.values; y=F.win.astype(float).values; mid=((F.a1p+F.b1p)/2).values; k=(mid>.05)&(mid<.95); ll=lambda p:-(y*np.log(p)+(1-y)*np.log(1-p)); f0=F["f0.0"].clip(.005,.995).values; print("==",series,"market",round(ll(mid)[k].mean(),4),"ours",round(ll(f0)[k].mean(),4),flush=True)
    for base in (30,60,120,300,900,1800):
        t0,r=leads(X,base); dv=r[np.clip(t-1-t0,0,len(r)-1)]; o=[]
        for be in (.5,1.,1.5,2.):
            p=np.clip(G.up(t.astype(float),T,K,X(t-1)*np.exp(be*dv)),.005,.995); g=pd.Series((ll(f0)-ll(p))[k]).groupby(F.start.values[k]).mean(); o.append(f"x{be}: {ll(p)[k].mean():.4f} (better by {g.mean():+.4f}, t {g.mean()/g.std()*len(g)**.5:+.1f})")
        # and does the lead explain our gap to the market?
        x=dv[k]; dl=(np.clip(G.up(t.astype(float),T,K,X(t-1)*np.exp(1e-4)),.005,.995)-f0)[k]*1e4; print(f"  mean of {base:4d} s, lead sd {1e4*dv.std():.2f} bp: "+" | ".join(o),"| the market has put",round(float((x*dl*(mid-f0)[k]).sum()/((x*dl)**2).sum()),2),"of it into its price",flush=True)

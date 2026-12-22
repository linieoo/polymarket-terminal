"""The live safe rule on 90 days of exact Chainlink prices: how often is the leader wrong once the rule would buy (without looking at the ask)?"""
import numpy as np, pandas as pd, time
from zoneinfo import ZoneInfo
t0=time.time(); D=np.load("/home/user/audit/d/cl90.npz"); S0=int(D["s0"]); cl,tw,bn,gap=(D[k] for k in("cl","tw","bn","gap")); cut=int(D["cut"]); n=len(cl); lx=np.log(cl); bad=np.isnan(cl); c0=np.r_[0,np.cumsum(np.nan_to_num(cl))]; nb=np.r_[0,np.cumsum(bad)]
def rv(k,w):
    d=np.zeros(n); q=(lx[k:]-lx[:-k])**2/k; d[k:]=np.nan_to_num(q); c=np.cumsum(d); o=np.full(n,np.nan); o[w:]=(c[w:]-c[:-w])/w; return np.maximum(o,1e-13)
r1,r10,r90=np.log(rv(1,60)),np.log(rv(10,300)),np.log(rv(10,5400)); C=(-3.22,.24,.30,.26); sig=np.exp(.5*(C[0]+C[1]*r1+C[2]*r10+C[3]*r90))
off=pd.read_pickle("/home/user/audit/work/off.pkl").dropna(); O5=off[off.index.str.contains("-5m-")]; O5.index=O5.index.str.rsplit("-",n=1).str[1].astype(int)-S0
st=np.arange(7200,n-300,300); K=tw[st].copy(); fin=tw[st+300].copy(); a=O5.reindex(st); late=st>=cut-60; K[late]=a.k.values[late]; fcol=[c for c in O5.columns if c!="k"][0]; fin[late]=a[fcol].values[late]
own=(c0[st-2]-c0[st-62])/60; ok=np.isfinite(K)&np.isfinite(fin)&(np.abs(K-own)<20)&(nb[st+300]-nb[st-62]==0); up=fin>=K
t=pd.to_datetime(st+S0,unit="s",utc=True).tz_convert("America/New_York"); us=(t.weekday<5)&(t.hour*60+t.minute>=570)&(t.hour*60+t.minute<600); usd=np.asarray(us)
def state(L,floor,lead=True,err=.6):
    """L seconds before the end: known are the tape to second i-2 and Binance to i-1"""
    i=st+300-L; e=st+298; r=L-2; sg=np.maximum(sig[i-2],floor); S=np.where(np.isnan(bn[i-1])|(not lead),cl[i-2],bn[i-1]+gap[i-2]); 
    if r>60: m=S; v=r-40.
    else:
        done=np.minimum(60-r,60)-1; done=max(done,0); A=(c0[e-60+done]-c0[e-60])/max(done,1); rest=60-done; m=(done*A+rest*S)/60; v=rest**3/10800.
    return m,m*sg*np.sqrt(v)
def zpath(floor=4e-5,Ls=range(240,9,-1)):
    return np.stack([(lambda m,s:(m-K)/np.sqrt(s*s+.36))(*state(L,floor)) for L in Ls],1)
if __name__=="__main__":
    Ls=np.arange(240,9,-1); Z=zpath(); np.save("/home/user/audit/d/cl90_z.npy",Z.astype(np.float32)); ts=st+S0; per=pd.cut(ts,[0,1792540800,1795132800,1797284400,1797524000,1797670800,2e9],labels=["22 Sep-21 Oct","21 Oct-20 Nov","20 Nov-14 Dec","14-17 Dec","17-19 Dec","19-21 Dec"]); print(ok.sum(),"windows ok of",len(st),round(time.time()-t0,1),"s")
    az=np.abs(Z); sgn=np.sign(Z); won=np.where(sgn>0,up[:,None],~up[:,None])
    for thr in (1.5,1.75,2.,2.5,3.):
        for wait in (0,3):
            hit=az>=thr
            if wait: hit=hit&np.concatenate([np.zeros((len(st),wait),bool),np.logical_and.reduce([ (az[:,wait-j:-j if j else None][:, :]>=thr)&(sgn[:,wait-j:-j if j else None]==sgn[:,wait:]) for j in range(1,wait+1)])],1) if 0 else hit
            if wait:
                h=hit.copy()
                for j in range(1,wait+1): h[:,j:]&=hit[:,:-j]&(sgn[:,:-j]==sgn[:,j:]); h[:,:j]=False
                hit=h
            f=hit.argmax(1); a=hit.any(1)&ok; w=won[np.arange(len(st)),f]; r=[]
            for p in per.categories: q=a&(per==p); r.append(f"{100*(1-w[q&~usd].mean()):.2f}% of {int((q&~usd).sum())}")
            q=a&~usd; u=a&usd; print(f"z>={thr} wait {wait}s: wrong {100*(1-w[q].mean()):.2f}% of {q.sum()} (US open {100*(1-w[u].mean()):.1f}% of {u.sum()}) |"," | ".join(r))

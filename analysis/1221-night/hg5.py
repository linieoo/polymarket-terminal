"""5-minute windows: results of buys without the luck of Bitcoin's direction (hedge on the corrected model's delta every 0.5 s)."""
import sys; sys.path.insert(0,"/home/user/audit/work"); import numpy as np, pandas as pd, fair01
C={}
def pdf5(z): return 8/(3*np.pi*np.sqrt(5))*0+ (np.interp(z,G0,G1))
G0=np.linspace(-30,30,60001); _p=fair01.t5(G0); G1=np.gradient(_p,G0)
def win(s,step=5):
    """grid ms, model p(Up), hedge gain from each grid time to the end for one share of Up"""
    if s in C: return C[s]
    f=fair01.fair(s,s+1,s+298)
    if f is None: C[s]=None; return None
    tg,p,z,sd,lead=f; left=s+300-tg/1000
    # share of the average still open: numeric, from the model itself
    sec=tg//1000; e=s+300-fair01.s0; st=e-62; now=sec-fair01.s0; clts=np.floor(fair01.g1[sec-fair01.a0,1]/1000).astype(np.int64)-fair01.s0; done=np.clip(np.minimum(np.minimum(clts,now),e-2)-st,0,60); w=(60-done)/60
    d=np.interp(z,G0,G1)*w/sd; i=np.arange(0,len(tg),step); dl=np.r_[np.diff(lead[i]),0.]; g=np.cumsum((d[i]*dl)[::-1])[::-1]; C[s]=(tg,i,p,d,lead,np.nan_to_num(g),z); return C[s]
def hedge(start,t_ms):
    """gain of the hedge for one share of Up bought at t_ms"""
    o=win(start)
    if o is None: return np.full(len(t_ms),np.nan)
    tg,i,p,d,lead,g,z=o; k=np.clip((np.asarray(t_ms)-tg[0])//100,0,len(tg)-1).astype(int); n=np.minimum(k//(i[1]-i[0])+1,len(i)-1); return d[k]*(lead[i[n]]-lead[k])+g[n]
def add(D,t,up):
    h=np.full(len(D),np.nan)
    for s,ix in D.groupby("start").indices.items(): h[ix]=hedge(int(s),t[ix])
    return np.where(up,h,-h)
if __name__=="__main__":
    import glob,pickle
    P=[pickle.load(open(p,"rb")) for p in sorted(glob.glob("/tmp/tt_?.pkl"))]; nw=sum(len(p["n"]) for p in P); print("windows",nw)
    for k in P[0]:
        if k=="n" or not any(x in k for x in("delay 0","delay 145")) or "any" in k: continue
        D=pd.concat([p[k] for p in P]).reset_index(drop=True); D=D[D.sh>0].reset_index(drop=True); dl=int(k.split("delay ")[1]); h=add(D,D.ts.values+dl,(D.side==0).values); fee=.05*D.paid*(1-D.paid); r=D.won-D.paid-fee; hr=r-h; ok=np.isfinite(hr); w=D.sh
        a=(r*w).groupby(D.start).sum(); b=(hr*w)[ok].groupby(D.start[ok]).sum(); t=lambda v:v.mean()/v.std()*len(v)**.5; print(f"{k:28s} fills {len(D):6d} windows {len(a):4d} raw {100*(r*w).sum()/w.sum():+.2f}c (t {t(a):+.1f}) sd {r.std():.2f} | hedged {100*(hr*w)[ok].sum()/w[ok].sum():+.2f}c (t {t(b):+.1f}) sd {hr.std():.2f}")

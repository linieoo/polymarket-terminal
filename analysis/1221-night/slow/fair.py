"""Fair prices for slower crypto markets: P(above K at T) and P(touch K before T) from the volatility forecast and two years of standardised moves.
Uses only minutes before t. Symmetrised, so no trend is assumed."""
import numpy as np, pickle, os, sys
import volm, volm2
from scipy.ndimage import maximum_filter1d
class Fair:
    def __init__(s, sym, cut=1793491200, ver=2):
        x=volm.load(sym); s.ts=x[:,0]; s.t0=s.ts[0]; s.o=np.log(x[:,1]); s.hi=np.log(x[:,2]); s.lo=np.log(x[:,3]); s.c=np.log(x[:,4]); s.lp=np.r_[s.o[0],s.c]
        r2=np.diff(s.lp)**2; m=pickle.load(open(f"/home/user/audit/slow/vol{2 if ver==2 else ''}-{sym}.pkl","rb")); s.ver=ver; s.se=m["season"]; s.H=np.array(m["H"]); s.b=np.array([m["b"][h][0] for h in m["H"]]); g=np.arange(int(s.ts[0]),int(s.ts[-1])+90*86400,60); cc=volm2.cell(g) if ver==2 else ((g//1800)%336).astype(int); u=r2/s.se[cc[:len(r2)]]; cs=np.concatenate([[0],np.cumsum(u)]); s.F=np.full((len(u)+1,len(volm.WIN)),np.nan)
        for j,w in enumerate(volm.WIN): s.F[w:,j]=(cs[w:]-cs[:-w])/w
        s.cse=np.concatenate([[0],np.cumsum(s.se[cc])]); s.cut=int((cut-s.t0)//60)
        p=f"/home/user/audit/slow/emp{2 if ver==2 else ''}-{sym}.pkl"
        if os.path.exists(p): s.emp=pickle.load(open(p,"rb"))
        else: s.emp=s._emp(); pickle.dump(s.emp,open(p,"wb"))
    def var(s,i,h):
        """total variance of the log move over the next h minutes, seen at minute index i (minutes < i known); i, h arrays"""
        i=np.asarray(i); h=np.maximum(np.asarray(h,float),1); L=np.log(s.F[i]); lv=np.stack([s.b[j,0]+L@s.b[j,1:] for j in range(len(s.H))],-1); q=np.interp(np.log(h),np.log(s.H),np.arange(len(s.H))); a=np.floor(q).astype(int); w=q-a; b=np.minimum(a+1,len(s.H)-1); ii=np.arange(len(i)); v=np.exp(lv[ii,a]*(1-w)+lv[ii,b]*w); e=np.minimum(i+np.ceil(h).astype(int),len(s.cse)-1); frac=h/np.ceil(h)
        return v*(s.cse[e]-s.cse[i])*frac
    def _emp(s):
        out={}
        for h in (15,60,240,720,1440,4320,10080,20160):
            i=np.arange(43200,s.cut-h,20 if h<=240 else 60); V=np.sqrt(s.var(i,np.full(len(i),h))); y=(s.lp[i+h]-s.lp[i])/V
            mx=maximum_filter1d(s.hi,h,origin=-(h//2))[i]; mn=-maximum_filter1d(-s.lo,h,origin=-(h//2))[i]   # over minutes i .. i+h-1
            up=(mx-s.lp[i])/V; dn=(s.lp[i]-mn)/V; g=np.linspace(0,8,401); S=lambda a:1-np.searchsorted(np.sort(a),g,side="left")/len(a)
            out[h]=(g,(S(y)+S(-y))/2,(S(np.maximum(up,0))+S(np.maximum(dn,0)))/2)
        return out
    def _tab(s,z,h,k):
        hs=np.array(sorted(s.emp)); q=np.interp(np.log(np.maximum(h,1)),np.log(hs),np.arange(len(hs))); a=np.floor(q).astype(int); w=q-a; b=np.minimum(a+1,len(hs)-1); g=s.emp[hs[0]][0]; z=np.clip(z,0,7.99); T=np.stack([s.emp[x][k] for x in hs]); j=z/.02; j0=np.floor(j).astype(int); f=j-j0; val=lambda r:T[r,j0]*(1-f)+T[r,np.minimum(j0+1,400)]*f; return val(a)*(1-w)+val(b)*w
    def idx(s,t): return np.clip(((np.asarray(t,float)-s.t0)//60).astype(int),0,len(s.ts))
    def above(s,t,T,K,S=None):
        """t, T in seconds, K dollars; S spot at t (default: close of the last full minute)"""
        i=s.idx(t); h=(np.asarray(T,float)-np.asarray(t,float))/60; x=np.log(K)-(s.lp[i] if S is None else np.log(S)); z=x/np.sqrt(s.var(i,h)); p=s._tab(np.abs(z),h,1); return np.where(z>=0,p,1-p)
    def touch(s,t,T,K,up,S=None):
        i=s.idx(t); h=(np.asarray(T,float)-np.asarray(t,float))/60; x=(np.log(K)-(s.lp[i] if S is None else np.log(S)))*np.where(up,1,-1); z=x/np.sqrt(s.var(i,h)); return np.where(z<=0,1.0,s._tab(np.maximum(z,0),h,2))
if __name__=="__main__":
    import time; t0=time.time()
    for sym in ("BTCUSDT","ETHUSDT"):
        f=Fair(sym); print(sym,"touch/terminal ratio at z=.5,1,1.5,2,3:",{h:[round(float(e[2][int(z/.02)]/e[1][int(z/.02)]),2) for z in (.5,1,1.5,2,3)] for h,e in f.emp.items()})
        # out of sample: Nov 1 - Dec 20
        for h in (60,240,1440,4320):
            i=np.arange(f.cut,len(f.ts)-h,60); t=f.ts[i]; S=np.exp(f.lp[i]); r=[]
            for d in (.25,.5,1,1.5,2,2.5):
                V=np.sqrt(f.var(i,np.full(len(i),h))); 
                for sg in (1,-1):
                    K=S*np.exp(sg*d*V); pa=f.above(t,t+h*60,K); a=(f.lp[i+h]>np.log(K)); mx=np.array([f.hi[k:k+h].max() for k in i]) if sg>0 else np.array([-f.lo[k:k+h].min() for k in i]); pt=f.touch(t,t+h*60,K,sg>0); hit=mx>=sg*np.log(K); r.append((sg*d,round(pa.mean() if sg>0 else 1-pa.mean(),3),round(a.mean() if sg>0 else 1-a.mean(),3),round(pt.mean(),3),round(hit.mean(),3)))
            print(" h",h,"(distance in sd, terminal forecast/real, touch forecast/real):",[r[k] for k in (0,2,4,6,8,10)],"| down",[r[k] for k in (1,3,5,7,9,11)])
    print(round(time.time()-t0,1),"s")

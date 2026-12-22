"""Jump taker: Coinbase or Binance moves, the book has not followed yet. Fill = print time at the exchange + L (feed + our order's way) + 100 ms hold.
fair = the book's mid just before the move + the model's slope times the move. Which L earns?"""
import sys, time; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/tmp"); import numpy as np, pandas as pd, numba as nb, pickle
import taker_tape as tt, fair01
from pxlib import load_px
@nb.njit(cache=True)
def play(ts, kd, px, sz, et, ex, S0, E, K, tg, sdv, L, hold, look, X, lo, hi, a0, usd, cool):
    """et, ex: the venue's prints (exchange time, price) inside the window. Decision at each print, using only the book up to that moment + L (what we would see when the order leaves, minus nothing).
    rows: t, side, ask, paid, shares, predicted value, left, move bp, mid 2 s after the fill"""
    n=len(ts); out=np.zeros((400,10)); c=0; BB=np.zeros(n,np.int64); BA=np.zeros(n,np.int64); VB=np.zeros(1001,np.int64); VA=np.zeros(1001,np.int64); bb=0; ba=1000
    for j in range(n):
        k=kd[j]; q=px[j]
        if k==4: VB[:]=0; VA[:]=0; bb=0; ba=1000
        elif k==0:
            VB[q]=sz[j]
            if sz[j]>0 and q>bb: bb=q
            elif sz[j]==0 and q==bb:
                while bb>0 and VB[bb]==0: bb-=1
        elif k==1:
            VA[q]=sz[j]
            if sz[j]>0 and q<ba: ba=q
            elif sz[j]==0 and q==ba:
                while ba<1000 and VA[ba]==0: ba+=1
        BB[j]=bb; BA[j]=ba
    B=np.zeros(1001,np.int64); A=np.zeros(1001,np.int64); i=0; last=-10**15; r0=0
    for e in range(len(et)):
        t=et[e]; left=(E-t)/1000.0
        if left<a0 or t-last<cool: continue
        while r0<e and et[r0]<t-look: r0+=1
        ref=ex[max(r0-1,0)]; mv=ex[e]-ref
        if mv==0: continue
        j=np.searchsorted(ts,t+L,side="right")-1; jr=np.searchsorted(ts,t-look+L,side="right")-1
        if j<0 or jr<0 or BB[j]<=0 or BA[j]>=1000 or BB[jr]<=0 or BA[jr]>=1000: continue
        g=int((t-tg[0])//100)
        if g<0 or g>=len(tg): continue
        sd=sdv[g]
        if not sd>0: continue
        mr=(BB[jr]+BA[jr])/2000.0; pc=min(max(mr,.02),.98); y=np.log(pc/(1-pc))/1.7; slope=np.exp(-y*y/2)/2.5066/sd   # density at the market's own z
        f=mr+slope*mv; s=0 if mv>0 else 1; a=BA[j]/1000.0 if s==0 else 1-BB[j]/1000.0; v=f if s==0 else 1-f
        if a<lo or a>hi or v-a-.05*a*(1-a)<X: continue
        last=t; te=t+L+hold
        while i<n and ts[i]<=te:
            k=kd[i]
            if k==4: B[:]=0; A[:]=0
            elif k==0: B[px[i]]=sz[i]
            elif k==1: A[px[i]]=sz[i]
            i+=1
        lim=a+1e-9; m_=usd; sh=0.0
        for r in range(1,1000):
            pr=r/1000.0
            if pr>lim: break
            q=A[r] if s==0 else B[1000-r]
            if q<=0: continue
            x=min(m_,q/100.0*pr); sh+=x/pr; m_-=x
            if m_<=1e-9: break
        j2=np.searchsorted(ts,te+2000,side="right")-1; m2=(BB[j2]+BA[j2])/2000.0
        out[c,0]=t; out[c,1]=s; out[c,2]=a; out[c,3]=(usd-m_)/sh if sh>0 else 0; out[c,4]=sh; out[c,5]=v; out[c,6]=left; out[c,7]=1e4*mv/ref; out[c,8]=m2 if s==0 else 1-m2; c+=1
        if c>=400: break
    return out[:c]
def run(W,ven,L,X,look=300,hold=100,lo=.08,hi=.92,a0=5,usd=20.,cool=1000):
    rows=[]
    for s,(recv,ts,kd,px,sz) in W.items():
        f=fair01.fair(s,s+1,s+299)
        if f is None: continue
        tg,p,z,sd,lead=f; tm=np.maximum.accumulate(ts).astype(np.int64); t0=s*1000; i0,i1=np.searchsorted(ven[0],[t0,t0+300000]); K=fair01.O5.k[s]
        # effective sd in dollars per unit of the final mean: a move in spot moves the mean by the open share of the average
        left=s+300-tg/1000; sh_open=np.clip(left/60,0,1); sde=np.where(sh_open>0,sd/np.maximum(sh_open,1e-3),np.nan)
        r=play(tm,kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64),ven[0][i0:i1],ven[1][i0:i1],0.,(s+300)*1000,K,tg,sde,L,hold,look,X,lo,hi,a0,usd,cool)
        if len(r): rows.append(np.column_stack([np.full(len(r),s),r[:,:9],np.full(len(r),float(fair01.O5.final[s]>=K))]))
    D=pd.DataFrame(np.concatenate(rows) if rows else np.zeros((0,11)),columns=["start","t","side","ask","paid","sh","v","left","mv","m2","up"]); D["won"]=np.where(D.side==0,D.up,1-D.up); return D
def summ(D,nm,nw):
    F=D[D.sh>0]; fee=.05*F.paid*(1-F.paid)
    if len(F)<5: print(nm,len(F)); return
    c=lambda v:100*np.nansum(v*F.sh)/F.sh.sum(); pn=(F.m2-F.paid-fee)*F.sh; pf=(F.won-F.paid-fee)*F.sh; w=pn.groupby(F.start).sum()
    print(f"{nm:34s} tries {len(D):5d} filled {100*len(F)/len(D):3.0f}% paid {F.paid.mean():.2f} expected {c(F.v-F.paid-fee):+.2f}c | 2 s later {c(F.m2-F.paid-fee):+.2f}c t {w.mean()/w.std()*len(w)**.5:+.1f} | final {c(F.won-F.paid-fee):+.2f}c | per day at $20: 2 s ${pn.sum()/nw*288:+.0f}, final ${pf.sum()/nw*288:+.0f}",flush=True)
if __name__=="__main__":
    a=int(sys.argv[1]); t0=time.time(); W=tt.load(a,4); src,recv,tp,pp,off=load_px(); V={}
    for nm,k in (("binance",2),("coinbase",1)):
        m=src==k; o=np.argsort(tp[m],kind="stable"); V[nm]=(tp[m][o].astype(np.int64),pp[m][o].astype(float)); 
        if a==0: print(nm,"prints",m.sum(),"feed delay ms p10/50/90",np.percentile((recv-tp)[m],[10,50,90]))
    out={"n":list(W)}
    for nm in V:
        for X in (.01,.02,.04):
            for L in (5,45,65,90,130,170): out[f"{nm} edge>={X} L={L}"]=run(W,V[nm],L,X)
    pickle.dump(out,open(f"/tmp/jp_{a}.pkl","wb")); print(a,round(time.time()-t0,1),"s")

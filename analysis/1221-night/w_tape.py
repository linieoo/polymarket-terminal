"""Skilled takers' fills found on the tapes to the millisecond: book before and after, Binance before and after (all signed in the direction bought)"""
import sys; sys.path.insert(0,"/home/user/audit/work"); sys.path.insert(0,"/tmp"); import numpy as np, pandas as pd, numba as nb, time, pickle
import taker_tape as tt, fair01
from pxlib import load_px
G=[647,6,116,23,445,844,2,15,123,31,1116,2334,3474,7075]
OFF=np.array([-3000,-1000,-500,-300,-200,-100,-50,-5,5,50,100,300,1000,2000,5000])
@nb.njit(cache=True)
def bbo(ts,kd,px,sz):
    n=len(ts); BB=np.zeros(n,np.int64); BA=np.zeros(n,np.int64); VB=np.zeros(1001,np.int64); VA=np.zeros(1001,np.int64); bb=0; ba=1000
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
    return BB,BA
def work(a,b):
    W=tt.load(a,b); T=pd.read_pickle("/tmp/wm_T.pkl"); T=T[(T.ser=="5m")&T.start.isin(list(W))]; rnd=T[T.pb.between(.1,.9)].sample(min(6000,len(T)),random_state=a).index; T=T[T.wallet.isin(G)|T.index.isin(rnd)].copy(); T["w"]=np.where(T.wallet.isin(G),T.wallet,-1)
    src,recv,tp,pp,off=load_px(); bi=src==2; o=np.argsort(tp[bi],kind="stable"); bt,bp=tp[bi][o],pp[bi][o]; rows=[]
    for s,g in T.groupby("start"):
        rc,ts,kd,px,sz=W[s]; tm=np.maximum.accumulate(ts); BB,BA=bbo(tm.astype(np.int64),kd.astype(np.int64),px.astype(np.int64),sz.astype(np.int64)); f=fair01.fair(s,s+1,s+298)
        tr=(kd==2)|(kd==3); it=np.nonzero(tr)[0]; tt_=tm[it]; tp_=px[it]; ts_=sz[it]
        for r in g.itertuples():
            p_up=int(round((r.pb if r.up else 1-r.pb)*1000)); lo=np.searchsorted(tt_,(r.ts-3)*1000); hi=np.searchsorted(tt_,(r.ts+2)*1000); c=np.nonzero((np.abs(tp_[lo:hi]-p_up)<=1)&(np.abs(ts_[lo:hi]-round(r.size*100))<=1))[0]
            if len(c)==0: continue
            e=it[lo+c[np.argmin(np.abs(tt_[lo+c]-r.ts*1000-500))]]; t=tm[e]; j=np.searchsorted(tm,t+OFF,side="right")-1; j=np.clip(j,0,None); m=(BB[j]+BA[j])/2000; ask=BA[j]/1000 if r.up else 1-BB[j]/1000; m=m if r.up else 1-m
            x=bp[np.clip(np.searchsorted(bt,t+OFF,side="right")-1,0,None)]; x0=bp[np.searchsorted(bt,t,side="right")-1]; sg=1 if r.up else -1
            pm=np.nan
            if f is not None: i=int((t-f[0][0])//100); pm=f[1][i] if 0<=i<len(f[1]) else np.nan; pm=pm if r.up else 1-pm
            rows.append((r.w,s,t,r.ts*1000-t,r.left,r.pb,r.size,r.win,pm,*m,*ask,*(1e4*sg*(x/x0-1))))
    return pd.DataFrame(rows,columns=["w","start","t","lagts","left","pb","size","win","pm"]+[f"m{o}" for o in OFF]+[f"a{o}" for o in OFF]+[f"x{o}" for o in OFF])
if __name__=="__main__":
    t0=time.time(); a=int(sys.argv[1]); D=work(a,4); D.to_pickle(f"/tmp/wt_{a}.pkl"); print(a,len(D),round(time.time()-t0,1),"s")

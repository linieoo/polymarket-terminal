"""What would snipers take from resting bids? Every second: our order still rests at (fair of a second ago - margin); if the coin has moved so far that the new fair price is under it, somebody hits it. Loss a day at $20 an order, per market type."""
import sys; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr"]; import numpy as np, pandas as pd, slowall, warnings; warnings.filterwarnings("ignore")
from scipy.special import ndtr
coin=sys.argv[1]; X=slowall.Spot(coin); end=(X.end//86400)*86400; days=int(sys.argv[2]) if len(sys.argv)>2 else 30; t=np.arange(end-days*86400,end); S=X(t); lr=np.log(S); r2=np.r_[0,np.cumsum(np.diff(lr[::5])**2)]; step={"btc":100.,"eth":5.}.get(coin)
v5=np.repeat(np.maximum((r2-np.r_[np.zeros(720),r2[:-720]])/np.minimum(np.arange(len(r2))+1,720),1e-10),5)[:len(t)]  # variance per 5 s, last hour
def loss(K,T,lo,hi,mm,age):
    """K,T arrays over t; market open for us while lo<=left minutes<=hi"""
    left=(T-t)/60.; sd=np.sqrt(v5/5*np.maximum(T-t,20.)); f=ndtr((lr-np.log(K))/sd); ok=(left>=lo)&(left<=hi); ok[:age]=False; f1=np.r_[np.full(age,.5),f[:-age]]; o=[]
    for m in mm:
        b=f1-m; a1=np.where(ok&(b>=.05)&(b<=.93),np.maximum(b-f-.005,0),0)*20/np.maximum(b,.05); c=1-f1-m; a2=np.where(ok&(c>=.05)&(c<=.93),np.maximum(c-(1-f)-.005,0),0)*20/np.maximum(c,.05); s=a1+a2; o.append((s.sum()/days,(s>0).sum()/days))
    return o
mm=(.03,.05,.07,.10); hr=(t//3600+1)*3600; o4=((t-3600*1)//14400+1)*14400+3600; noon=((t-17*3600)//86400+1)*86400+17*3600; c60=np.r_[0,np.cumsum(S)]; A=lambda s:(lambda i:np.where((i>=60)&(i<=len(S)),(c60[np.clip(i,0,len(S))]-c60[np.clip(i-60,0,len(S))])/60,np.nan))((s-t[0]).astype(int))
for age in (1,):
    R={"hourly window":loss(np.nan_to_num(A(hr-3600),nan=1.),hr-40,4,56,mm,age),"4-hour window":loss(np.nan_to_num(A(o4-14400),nan=1.),o4-40,4,230,mm,age)}
    m15=(t//900+1)*900; R["15m window"]=loss(np.nan_to_num(A(m15-900),nan=1.),m15-40,1.5,14,mm,age)
    if step:
        tot=np.zeros((len(mm),2))
        for k in range(-7,8): tot+=np.array(loss((np.round(S[np.clip(hr-t[0]-3600,0,len(S)-1)]/step)+k)*step,hr,4,59.5,mm,age))
        R["hourly strikes, last hour"]=[tuple(x) for x in tot]
        big={"btc":2000.,"eth":100.}[coin]; tot=np.zeros((len(mm),2))
        for k in range(-3,4): tot+=np.array(loss((np.round(S[np.clip(noon-t[0]-10800,0,len(S)-1)]/big)+k)*big,noon,4,180,mm,age))
        R["noon strikes, last 3 h"]=[tuple(x) for x in tot]
    for nm,o in R.items(): print(f"{coin} {nm:26s} {age} s | "+" | ".join(f"{100*m:.0f}c under: ${x[0]:5.1f}/day in {x[1]:4.0f} hits" for m,x in zip(mm,o)),flush=True)

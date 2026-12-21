"""Does the banded rule also earn in calm hours? 17-21 Dec at shown asks (fresh books), by the model's volatility and by time left; and where last week's calm sits in the 90 days"""
import numpy as np, pandas as pd, datetime as dt
F=pd.read_pickle("/home/user/audit/work/F7.pkl"); f=F[(F.ts-F.exch_ts<=300)&F.agree].sort_values("ts"); m=np.zeros(len(f),bool)
for lo,hi,z in ((.7999,.95,1.5),(.95,.98,1.75),(.98,.99,2)): m|=((f.askd>lo+1e-9)&(f.askd<=hi+1e-9)&(f.z>=z)).values
X=f[m&f.secs_left.between(10,240).values].drop_duplicates("start").copy(); X["r"]=X["x-0.5"]/X.askd-1-.05*(1-X.askd); X["bpm"]=1e4*np.sqrt(X.v3*60)
def tab(k,nm):
    print(nm); 
    for b,g in X.groupby(k,observed=True): print(f"   {b}: {len(g)} buys, wrong {int((g.won==0).sum())} = {100*(g.won==0).mean():.1f}%, ask {g.askd.mean():.3f}, {100*g.r.mean():+.2f}%/buy, total {g.r.sum():+.2f}, P1 {100*g.r[g.per=='P1'].mean():+.2f} P2 {100*g.r[g.per=='P2'].mean():+.2f}")
tab(pd.qcut(X.bpm,4,precision=2),"by volatility (bp per minute)"); tab(pd.cut(X.secs_left,[9,30,60,90,120,180,240]),"by seconds left"); tab(pd.cut(X.askd,[.79,.9,.93,.95,.97,.98,.99]),"by ask")
D=np.load("/home/user/audit/d/b90.npz"); c=np.load("/home/user/audit/d/b90_c.npy"); s0=int(D["s0"]); lv=c[0]+c[2]*np.log(D["r5"])+c[3]*np.log(D["r10"])+c[4]*np.log(D["r90"]); st=D["st"]; b=1e4*np.sqrt(np.exp(lv[st+150])*60); d=(s0+st)//86400
print("90 days bp/min quintile edges",np.round(np.nanquantile(b,[.05,.2,.4,.6,.8,.95]),1)); w=d>=d.max()-6; print("last 7 days",np.round(np.nanquantile(b[w],[.05,.2,.4,.6,.8,.95]),1)); 
Z=np.load("/home/user/audit/d/b90z.npz"); Zz,L,up=Z["Z"],Z["L"],Z["up"]
s=np.where(Zz>=2,1,np.where(Zz<=-2,-1,0))*((L<=240)&(L>=10)); h=(s!=0).any(1); k=(s!=0).argmax(1); wr=(s[np.arange(len(s)),k]>0)!=up; e=np.array([0,2,3,4,5,7,10,15,100])
print("wrong at z>=2 by bp/min over 90 days:"," ".join(f"{e[i]}-{e[i+1]}: {100*wr[h&(b>=e[i])&(b<e[i+1])].mean():.2f}% ({(h&(b>=e[i])&(b<e[i+1])).sum()})" for i in range(len(e)-1)))

"""Are the trades' time stamps the moment of the match, or later? Which Binance second explains the traded price best, before and after NEX (14 Dec 15:00 UTC)."""
import sys,glob; sys.path[:0]=["/home/user/audit/slow","/home/user/audit/hr","/home/user/audit/work"]; import numpy as np, pandas as pd, hist, fix15, warnings; warnings.filterwarnings("ignore")
def curve(G,J,lo,T,lags):
    """J: ts, pm (price of Up side by the trade); lo, T(eff end) arrays"""
    X=G.X; e=[]
    for L in lags: f=G.up(J.ts.values.astype(float),T,lo,X(J.ts.values-L)); e.append(np.sqrt(np.mean((f-J.pm.values)**2)))
    return np.array(e)
coin=sys.argv[1]; G=fix15.Fix15(coin,cut="2026-11-25"); X=G.X; lags=np.arange(-6,13)
import altz
fs=sorted(glob.glob("/home/user/audit/d/takers/out/takers-15m-*.csv.zst" if coin=="btc" else f"/home/user/audit/d/alt5/out/alt-{coin}-15m-*.csv.zst")); nex=pd.Timestamp("2026-12-14 15:00").timestamp()
O={}
for f in fs:
    x=altz.z_(f); x["ts"]=x.ts.astype(int); A=lambda t:np.mean([X(t-j) for j in range(1,61)],axis=0); x["up"]=np.where(x.outcome=="Up",x.price,1-x.price); buyup=(x.outcome=="Up")==(x.side.str[0]=="B"); x["pm"]=x.up; left=x.start+900-x.ts; k=(left>60)&(left<330)&(x.pm>.2)&(x.pm<.8); x=x[k]
    for lab,g in (("",x),):
        d=f[-16:-8]; g2=[(d,g)] if not (d=="20261214") else [(d+" before",g[g.ts<nex]),(d+" after",g[g.ts>=nex])]
        for n,h in g2:
            if len(h)<200: continue
            c=curve(G,h,A(h.start.values),h.start.values+900-40.,lags); q=np.polyfit(lags[max(c.argmin()-2,0):c.argmin()+3],c[max(c.argmin()-2,0):c.argmin()+3],2); O[n]=(lags[c.argmin()],round(-q[1]/2/q[0],2),len(h),round(100*c.min(),1),round(100*c[lags==0][0],1),round(100*c[lags==3][0],1))
for k,v in O.items(): print(coin,k,"best lag",v[0],"(fit",v[1],") trades",v[2],"misfit c at best",v[3],"at 0 s",v[4],"at 3 s",v[5])

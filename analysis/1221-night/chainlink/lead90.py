"""Which nowcast of Chainlink is best? lead = Binance now + slow average of (Chainlink - Binance d seconds earlier), 90 days of seconds."""
import numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
D=np.load("/home/user/audit/d/cl90.npz"); cl,bn=D["cl"],D["bn"]; n=len(cl); i=np.arange(8000,n-100,7); i=i[np.isfinite(cl[i-2])&np.isfinite(bn[i-1])]
def lead(a,d):
    g=cl.copy(); g[d:]=cl[d:]-bn[:n-d]; g[:d]=np.nan; G=pd.Series(g).ewm(alpha=a,ignore_na=True).mean().values; return bn[i-1]+G[i-2]
S=cl[i-2]; H=(3,10,30,60); base={h:np.nanstd((cl[i+h]-S)/S)*1e4 for h in H}; print("Chainlink's own last value, error in bp:",{h:round(v,4) for h,v in base.items()})
half=i<n//2
for a in (.05,.02,.01,.004,.001):
    print("alpha",a," ".join(f"d={d}: "+"/".join(f"{np.nanstd((cl[i+h]-L)/S)*1e4:.4f}" for h in H) for d in (0,1,2,3) for L in [lead(a,d)]))
# slope: how much of the exchanges' gap comes through
for a,d in ((.05,0),(.02,1),(.01,1),(.01,2),(.004,1)):
    L=lead(a,d); q=(L-S)/S*1e4; r=[]
    for h in (3,10,30,60):
        y=(cl[i+h]-S)/S*1e4; k=np.isfinite(y)&np.isfinite(q)&(np.abs(q)<20); r.append(round(float((q[k]*y[k]).sum()/(q[k]**2).sum()),3))
    print("a",a,"d",d,"slope of the future Chainlink move on the nowcast's gap at 3/10/30/60 s:",r,"sd of the gap",round(float(np.nanstd(q)),3),"bp")

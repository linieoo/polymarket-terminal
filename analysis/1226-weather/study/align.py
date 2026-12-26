from base import *
T=pd.read_pickle("trades.pkl"); P=pd.read_pickle("prices.pkl"); J=(P.ev.values.astype("int64")*16+P.mk.values)*(1<<34)+P.ts.values; pp=P.p.values
print("minute marks of the points (mod 60):",np.bincount((P.ts.values//60)%60)[:60].tolist()); 
for a,b in ((dt.date(2026,11,2),dt.date(2026,11,12)),(dt.date(2026,12,5),dt.date(2026,12,16))):
    x=T[(T.date>=a)&(T.date<=b)&(T.kind=="high")&(T.c>.1)&(T.c<.9)&(T.h>6)&(T.h<15)]; x=x.sample(min(len(x),60000),random_state=1); py=np.where(x.yes==1,x.price,1-x.price); k=(x.ev.values.astype("int64")*16+x.mk.values)*(1<<34)
    out=[]
    for lag in (-3600,-1800,-1200,-900,-600,-450,-300,-240,-180,-120,-60,0,60,120,300,600,1800):
        q=k+x.ts.values+lag; i=np.searchsorted(J,q,side="right")-1; ok=(i>=0)&((J[np.maximum(i,0)]>>34)==(k>>34)); out.append((lag,round(float(np.abs(py[ok]-pp[i[ok]]).mean())*100,2)))
    print(a,b,"mean |trade price - series price at t+lag| in cents:",out)

from base import *
T=pd.read_pickle("trades.pkl"); P=pd.read_pickle("prices.pkl"); J=(P.ev.values.astype("int64")*16+P.mk.values)*(1<<34)+P.ts.values; pp=P.p.values
x=T[(T.date>=dt.date(2026,12,5))&(T.date<=dt.date(2026,12,16))&(T.kind=="high")&(T.c>.1)&(T.c<.9)&(T.h>-12)&(T.h<8)].sample(60000,random_state=1)
k=(x.ev.values.astype("int64")*16+x.mk.values)*(1<<34); i=np.searchsorted(J,k+x.ts.values,side="right")-1; ok=(i>=0)&((J[np.maximum(i,0)]>>34)==(k>>34)); s=np.where(ok,pp[i],np.nan); age=np.where(ok,(k+x.ts.values-J[i]),np.nan)
x=x.assign(s=s,age=age)
for y in (1,0):
    for b in (1,0):
        z=x[(x.yes==y)&(x.buy==b)]; print("yes",y,"buy",b,"n",len(z),"|price-s| %.3f |1-price-s| %.3f"%((z.price-z.s).abs().mean(),(1-z.price-z.s).abs().mean()), "median %.3f"%((z.price if y else 1-z.price)-z.s).abs().median())
d=((np.where(x.yes==1,x.price,1-x.price))-x.s).abs(); print(d.describe(percentiles=[.1,.25,.5,.75,.9]).round(3).to_dict()); x["d"]=d
print(x.groupby("city",observed=True).d.median().sort_values().round(3).to_dict()); print(x.groupby("mk").d.median().round(3).to_dict())
b=x[x.d>.2].head(12); print(b[["ev","mk","city","kind","yes","buy","price","ts","s","age"]].to_string())

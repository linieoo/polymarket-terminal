from base import *
from followlow import T,B,bk,bid,ask,bt
# for how long had the offer been there that the hourly operator took?
def look(ev,mk,t):
    k=(int(ev)*16+int(mk))*(1<<34)+int(t); i=np.searchsorted(bk,k,side="right")-1; return i if i>=0 and (bk[i]>>34)==(k>>34) and t-bt[i]<900 else None
for w,kind in (("6cd2a3a016","lowe"),("93dd5294fb","high"),("a3f0b63cc3","high"),("eb1b3ef272","high"),("7cb284668a","high")):
    x=T[(T.wallet==w)&(T.kind==kind)&(T.c>.03)&(T.c<.95)&(T.ts>=B.t.min()+7200)].sort_values("ts"); x=x[x.groupby(["ev","mk","bet"]).ts.diff().fillna(1e9)>1800]; row=[]
    for m in (1,3,6,10,20,30,45,60,120):
        g=[];d=[]
        for r in x.itertuples():
            i=look(r.ev,r.mk,r.ts-60*m)
            if i is None: continue
            a=ask[i] if r.bet else 1-bid[i]; g.append(a<=r.c+.0051); d.append(min(a,1)-r.c)
        row.append(f"{m} min before: {100*np.mean(g):.0f}% ({100*np.median(d):+.1f}c)")
    print(w,kind,"n",len(x),"| offer already there at his price or better: "+", ".join(row))

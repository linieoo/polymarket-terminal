"""Were the assumed sales real? Every sale of the rule "sold at 5c over our price" in December against the real takers who sold the same side around the same time."""
from seconds import *; from bytime import *
from rules import hs
X=tape(); R=rows(m,first=14*86400,since='2026-12-01',pre=36)
def exits(R,th=.03,out=.05):
    pos={}; L=[]
    for x in R:
        if x['now']<x['a']-36*3600 or x['left']<1: continue
        me=x['m']; h=hs(me,x['now'],x['a'])
        for i in range(len(me)):
            for sd in ('yes','no'):
                k=(x['slug'],i,sd); f=x['p'][i] if sd=='yes' else 1-x['p'][i]; mid=me[i] if sd=='yes' else 1-me[i]
                if not x['fresh'][i]: continue
                if k in pos and pos[k]:
                    b=mid-h[i]
                    if .001<b<.999 and b-fee(b)>=f+out: L.append((x['slug'],i,sd,x['now'],b,f,pos[k],x['left'])); pos[k]=None; continue
                c=mid+h[i]
                if c<.995 and c>.001 and f-c-fee(c)>=th and k not in pos: pos[k]=c
    return L
L=exits(R); print(len(L),'simulated sales'); acc=[]
for s,i,sd,now,b,f,c,left in L:
    if s not in X: continue
    x=X[s]; d=-1 if sd=='yes' else 1               # somebody sells our side: Yes sold, or No sold (= Yes bought)
    for lo,hi in ((-300,300),(-600,3600)):
        p0,p1=np.searchsorted(x['t'],[now+lo,now+hi]); q=[j for j in range(p0,p1) if x['k'][j]==i and x['d'][j]==d]
        pr=[x['p'][j] if d<0 else 1-x['p'][j] for j in q]; z=[x['z'][j] for j in q]
        acc.append((lo,b,f,np.nan if not q else np.average(pr,weights=z),sum(a*k for a,k in zip(z,pr)),c,left))
A=np.array(acc,float)
for lo in (-300,-600):
    a=A[A[:,0]==lo]; ok=~np.isnan(a[:,3]); print('within 5 min either way' if lo==-300 else 'from 10 min before to an hour after',len(a),'sales, with a real seller',ok.sum(),'| assumed',a[ok,1].mean().round(4),'real',a[ok,3].mean().round(4),'difference: mean',(a[ok,3]-a[ok,1]).mean().round(4),'median',np.median(a[ok,3]-a[ok,1]).round(4),'+-',(np.std(a[ok,3]-a[ok,1])/math.sqrt(max(ok.sum(),1))).round(4),'| our fair price then',a[ok,2].mean().round(4),'paid',a[ok,5].mean().round(4),'| money of real sellers: median $',np.median(a[ok,4]).round())

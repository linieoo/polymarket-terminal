"""Were the prices of the simulated purchases really there? The real takers' prices on the same side around the same minute, December."""
from seconds import *; from bytime import *
X=tape(); R=rows(m,first=14*86400,since='2026-12-01',pre=36); B=buys([x for x in R],.03); print(len(B),'simulated buys in',len({b['slug'] for b in B}),'markets'); say('all',B)
import collections
acc=[];miss=0
for x in R: pass
idx={}
done=set()
def sim(R,th):
    out=[]
    for x in R:
        me=x['m']; h=half_spread(me)
        for i in range(len(me)):
            if not x['fresh'][i]: continue
            for sd in ('yes','no'):
                c=me[i]+h[i] if sd=='yes' else 1-me[i]+h[i]; f=x['p'][i] if sd=='yes' else 1-x['p'][i]
                if c>=.995 or c<=.001 or f-c-fee(c)<th or (x['slug'],i,sd) in done: continue
                done.add((x['slug'],i,sd)); out.append((x['slug'],i,sd,x['now'],c,f,x['w'],x['a']))
    return out
L=sim(R,.03); 
for s,i,sd,now,c,f,w,a in L:
    if s not in X: continue
    x=X[s]; d=1 if sd=='yes' else -1; p0,p1=np.searchsorted(x['t'],[now-300,now+3600]); q=[j for j in range(p0,p1) if x['k'][j]==i and x['d'][j]==d]
    if not q: miss+=1; acc.append((s,sd,c,f,np.nan,0,now,a,(i==w)==(sd=='yes'))); continue
    pr=[x['p'][j] if d>0 else 1-x['p'][j] for j in q]; sz=[x['z'][j]*p for j,p in zip(q,pr)]
    acc.append((s,sd,c,f,pr[0],sum(sz),now,a,(i==w)==(sd=='yes')))
A=np.array([(z[2],z[3],z[4],z[5],z[6]<z[7],z[8]) for z in acc],float); ok=~np.isnan(A[:,2])
print('no taker on our side within the hour:',miss,'of',len(acc)); print('assumed price',A[ok,0].mean().round(4),'price the next real taker paid',A[ok,2].mean().round(4),'difference c median',np.median(A[ok,2]-A[ok,0]).round(4),'mean',(A[ok,2]-A[ok,0]).mean().round(4),'90%',np.percentile(A[ok,2]-A[ok,0],90).round(4),' money of takers on our side in that hour: median $',np.median(A[ok,3]).round())
for nm,k in (('before the start',A[:,4]==1),('after',A[:,4]==0)):
    j=ok&k; print(nm,j.sum(),'assumed',A[j,0].mean().round(4),'real',A[j,2].mean().round(4),'won',A[j,5].mean().round(3),'gain at assumed',(A[j,5]-A[j,0]).mean().round(4),'at real prices',(A[j,5]-A[j,2]).mean().round(4))

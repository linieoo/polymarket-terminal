"""Where the gain sits, on all 13 months with the unchanged model; and how much weight the model deserves next to the price (fitted on the past only)."""
from bytime import *; import pickle
from scipy.optimize import minimize
f='/tmp/elonrows.pkl'
al=rows(m,first=14*86400,pre=48); pickle.dump(al,open(f,'wb'))
k=lambda b: datetime.fromtimestamp(b,NY).strftime('%Y-%m')
A=[x for x in al if x['now']>=x['a']]; print(len(al),len(A),'moments'); B=buys(A,.03)
say('all, edge 3c',B); say('  before October',[b for b in B if k(b['b'])<'2026-10'])
for d in ((0,3),(5,9),(20,40)): say(f'markets of {d[0]}-{d[1]} days',[b for b in B if d[0]<=b['days']<d[1]])
for sd in ('yes','no'):
    for p in ((0,.03),(.03,.08),(.08,.2),(.2,.4),(.4,.7),(.7,.9),(.9,1)): say(f'{sd} cost {p[0]}-{p[1]}',[b for b in B if b['sd']==sd and p[0]<=b['c']<p[1]])
for l in ((1,6),(6,12),(12,24),(24,48),(48,96),(96,170),(170,800)): say(f'buying only {l[0]}-{l[1]} h before the end',buys(A,.03,left=l))
print('before the count starts'); Q=[x for x in al if x['now']<x['a']]; say('edge 2c',buys(Q,.02)); say('edge 3c',buys(Q,.03)); say('edge 5c',buys(Q,.05))
# weights: q ~ model^al x price^be, by hours left, fitted on the months before
def pool(p,x): q=np.exp(p[0]*np.log(np.maximum(x['p'],1e-4))+p[1]*np.log(np.maximum(x['m']/x['m'].sum(),5e-4))); return q/q.sum()
for lo,hi in ((3,12),(12,24),(24,48),(48,96),(96,170)):
    R=[x for x in A if lo<=x['left']<hi and x['days']<10]; tr=[x for x in R if k(x['b'])<'2026-07']; te=[x for x in R if k(x['b'])>='2026-07']
    f=lambda p:-np.mean([math.log(pool(p,x)[x['w']]) for x in tr])+.01*((p-np.array([.5,.5]))**2).sum()
    r=minimize(f,[.5,.5],method='Nelder-Mead').x; s=lambda p,R: np.mean([math.log(pool(p,x)[x['w']]) for x in R])
    print(f'{lo}-{hi} h: weight model {r[0]:.2f} price {r[1]:.2f} | later months: price alone {s([0,1],te):.3f}, model alone {s([1,0],te):.3f}, together {s(r,te):.3f}, half and half {s([.5,.5],te):.3f}',len(tr),len(te))

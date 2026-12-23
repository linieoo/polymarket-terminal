"""The best rule of allthree.py (1c and a quarter of the cost, either side, sold at 5c over our price): dearer spreads, without the cheapest, by thirds, by side."""
from allthree import *
import numpy as np
def full(nm,mult=1.,**kw):
    r=[]
    for k,(s,R) in SETS.items(): rules.HS={a:tuple(mult*s*x for x in v) for a,v in base.items()}; r.append(cell(run(R,**kw)))
    print(f'{nm:40s}','   '.join(f'{x[0]:36s}' for x in r),f'{sum(x[1] for x in r)/math.sqrt(3):6.2f}',flush=True)
K=dict(th=.01,rel=.25,out=.05)
print(' '*40,'   '.join(f'{k:36s}' for k in SETS))
full('as above',**K); full('spreads x1.5',1.5,**K); full('spreads x2',2.,**K); full('spreads x3',3.,**K)
for p in (.02,.03,.05,.10): full(f'nothing under {p*100:.0f}c',pmin=p,**K)
full('only no',side='no',**K); full('stake $50, 200 shares',stake=50.,**K)
full('up to 4 buys, 12 h apart',maxbuys=4,**K); full('half the market\'s price',w=.5,**K); full('sold at fair +0c',th=.01,rel=.25,out=0.); full('sold at +25% and 1c... of fair: +2c',th=.01,rel=.25,out=.02)
full('1c + 50%',th=.01,rel=.5,out=.05); full('1c + 15%',th=.01,rel=.15,out=.05); full('2c + 25%',th=.02,rel=.25,out=.05)
for k,(s,R) in SETS.items():
    rules.HS={a:tuple(s*x for x in v) for a,v in base.items()}; B=run(R,**K); B.sort(key=lambda b:b['b']); q=np.array_split(np.array([b['pnl'] for b in B]),4); ev={}
    for b in B: ev[b['slug']]=ev.get(b['slug'],0)+b['pnl']
    v=sorted(ev.values(),reverse=True); c=sum(b['cost'] for b in B)
    # money tied up
    tm=sorted([(b['b']-0,0) for b in B]); print(k,'by quarter of the buys',[round(x.sum()) for x in q],'| total',round(sum(v)),'without the best 5 markets',round(sum(v[5:])),'| average buy $%.0f'%(c/len(B)),'| sold early',round(np.mean([b['won'] not in (True,False) for b in B])*100),'%')

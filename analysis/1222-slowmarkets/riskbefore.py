"""What tells beforehand where a waiting order will be hit by a price that then stays?  Past week, 1,122 paying markets, minute prices and all trades.   PYTHONPATH=<repo>/src riskbefore.py DIR(pastfarm) OUT_PREFIX   (fills F and hours E with what was known before)"""
import sys, math, bisect, collections, re
from pathlib import Path
import gzrows, numpy as np, pandas as pd
from pastfarmsim import markets, Prices, simulate, DAY
from polysim.rewards import seconds
D=Path(sys.argv[1]); N,BACK=25,.4
ms=markets(D); tr={r['c']:r['x'] for r in gzrows.rows(D/'trades.jsonl.gz')}
SAY=re.compile(r'\bsay\b|\bmention|during (his|her|their|the)|how many times',re.I)
def rng(px,t,back):
    i=bisect.bisect_right(px.t,t); k=max(bisect.bisect_right(px.t,t-back)-1,0)
    x=px.p[k:i]; return max(x)-min(x) if x else np.nan
def feats(m,px,t):
    p=px.at(t); 
    q=px.at(t-DAY)
    return dict(d24=abs(p-q) if p is not None and q is not None else np.nan,p=p,r1=rng(px,t,3600),r6=rng(px,t,21600),r24=rng(px,t,DAY),n24=bisect.bisect_right(px.t,t)-bisect.bisect_right(px.t,t-DAY),left=(m['end']-t)/DAY if m['end'] else 1e4,age=(t-seconds(m['created']))/DAY)
F,E=[],[]
for r in gzrows.rows(D/'prices.jsonl.gz'):
    c,m=r['c'],ms[r['c']]
    if len(r['px'])<2: continue
    px=Prices(r['px']); first,last=px.t[0],px.t[-1]
    tick=.001 if any(abs(q*100-round(q*100))>1e-6 for q,_ in m['book'].bids[:20]+m['book'].asks[:20]) else .01
    base=dict(c=c,v=m['v'],rate=m['rate'],least=m['min'],say=bool(SAY.search(m['q'])),ev=m['event'],vol=m['vol'])
    for t in np.arange(first+DAY,last-21600,3600):  # one row an hour in which we would quote
        f=feats(m,px,t)
        if f['p'] is not None and .1<=f['p']<=.9 and f['left']>=1.5: E.append(base|f)
    for jump in ('','all','worst'):
        for t,yes,o,got in simulate([y for y in tr.get(c,[]) if y[0]>=first],px,m['v'],N,BACK,.5,2,tick,jump):
            if t<first+DAY or t>last-21600: continue
            f=feats(m,px,t-61)
            if f['p'] is None or not .1<=f['p']<=.9 or f['left']<1.5: continue
            s=1 if yes else -1
            F.append(base|f|dict(jump=jump,n=got,l6=-got*s*(px.at(t+21600)-o),end=-got*s*(px.p[-1]-o)))
F,E=pd.DataFrame(F),pd.DataFrame(E); F.to_pickle(sys.argv[2]+'F.pkl'); E.to_pickle(sys.argv[2]+'E.pkl')
print(len(F),'fills',len(E),'market hours',E.c.nunique(),'markets')

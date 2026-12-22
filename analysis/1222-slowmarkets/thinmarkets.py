"""Does a market that has just become thin (and so pays much) jump more often?  Every minute of the tape: pay of a 25-share quote at 0.4 of v, and what is lost on it within the next minute (judged 30 minutes later).   PYTHONPATH=<repo>/src thinmarkets.py DIR(rewardtape) OUT.pkl [back]"""
import sys, json, time, bisect, collections
import gzrows, numpy as np, pandas as pd
from pathlib import Path
from polysim.rewards import RewardBot, Pool, middle, seconds, WORDS, WEATHER
from polysim.slowfeed import Book
D=Path(sys.argv[1])
rows=lambda pat:(r for f in sorted(D.glob(pat)) for r in gzrows.rows(f))
terms={r['c']:r for r in rows('terms*.jsonl.gz')}
B=collections.defaultdict(list); marks=[]
for r in rows('books-*.jsonl.gz'):
    if 'n' in r: marks.append(r['t']); continue
    B[r['c']].append((r['t'],Book([tuple(x) for x in r['b']],[tuple(x) for x in r['a']])))
TR=collections.defaultdict(list)
for r in rows('trades-*.jsonl.gz'):
    at,first,buy,p,n=r['x']; TR[r['c']].append((at,first==buy,p if first else 1-p,n))
bot=RewardBot.make('x',usd=25,back=float(sys.argv[3]) if len(sys.argv)>3 else .4,words=1,mid_min=.1)
out=[]
M=np.array(marks); print(len(M),'minutes',len(B),'markets')
for c,bs in B.items():
    t=terms[c]
    if (t['min'] or 0)>25 or WEATHER.search(t['q']): continue
    p=Pool(c,t['token'],'',t['slug'],t['q'],t['event'],seconds(t['end']),t['rate'],(t['v'] or 0)/100,t['min'] or 0,t['vol'] or 0,seconds(t['made']) if t.get('made') else 0)
    if p.v<=0: continue
    tb=[x[0] for x in bs]; tr=sorted(TR[c]); tt=[x[0] for x in tr]
    prev=None; mids=[]; seq=[]
    for m in marks:
        i=bisect.bisect_right(tb,m)-1
        if i<0: seq.append(None); continue
        bk=bs[i][1]; mid=middle(bk,p.least) if bk.bids and bk.asks else None
        if mid is None or not .1<=min(mid,1-mid): seq.append((mid,0,None,bk)); continue
        o=bot.place(p,bk); seq.append((mid,bot.expects(p,bk) if o else 0,o,bk))
    for k in range(len(marks)-1):
        a,b=seq[k],seq[k+1]
        if a is None or b is None or a[2] is None or a[1]<=0 or marks[k+1]-marks[k]>130: continue
        later=next((seq[j][0] for j in range(min(k+31,len(marks)-1),k,-1) if seq[j] and seq[j][0]),None)
        if later is None: continue
        bid,ask=a[2]; loss=n=0.
        nb=b[3]
        if nb.bids and nb.bids[0][0]>=ask.price-1e-9: x=min(25,sum(s for q,s in nb.bids if q>=ask.price-1e-9)); loss+=x*(later-ask.price); n+=x
        if nb.asks and nb.asks[0][0]<=bid.price+1e-9: x=min(25,sum(s for q,s in nb.asks if q<=bid.price+1e-9)); loss+=x*(bid.price-later); n+=x
        if not n:
            for j in range(bisect.bisect_right(tt,marks[k]+1),bisect.bisect_right(tt,marks[k+1]+1)):
                _,up,q,s=tr[j]
                if up and q>ask.price+1e-9: x=min(25,s); loss+=x*(later-ask.price); n+=x
                if not up and q<bid.price-1e-9: x=min(25,s); loss+=x*(bid.price-later); n+=x
        past=[seq[j][1] for j in range(max(0,k-60),k) if seq[j]]
        out.append((c,p.event,k,a[1],np.median(past) if len(past)>=20 else np.nan,loss,n,(marks[k]-p.created)/3600,p.volume,bool(WORDS.search(p.question)),p.v,(p.end-marks[k])/86400,p.rate))
X=pd.DataFrame(out,columns='c ev k pay med loss n age vol word v left rate'.split()); X.to_pickle(sys.argv[2]); print(len(X),'market minutes, hours',round(len(X)/60),'fills',(X.n>0).sum(),'words',X.word.sum())

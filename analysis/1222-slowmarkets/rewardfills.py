"""Every fill of the reward bots judged with minute prices from the exchange: what happened before and after, and which markets made the loss.   PYTHONPATH=<repo>/src rewardfills.py DIR(fillprices.py) telemetry.jsonl [SINCE, unix seconds]"""
import sys, json, time, bisect, collections
import gzrows, numpy as np, pandas as pd
from polysim.rewards import WORDS
D=sys.argv[1].rstrip('/')+'/'; SINCE=float(sys.argv[3]) if len(sys.argv)>3 else 1797966900
PX={r['c']:([x[0] for x in r['px']],[x[1] for x in r['px']]) for r in gzrows.rows(D+'prices.jsonl.gz')}
BK=json.load(open(D+'books.json'))
R=[json.loads(x) for x in open(sys.argv[2])]
now=R[-1]['ts']/1000; print('record until',time.strftime('%H:%M:%S',time.gmtime(now)),len(PX),'markets with prices')
def at(c,t):
    T,P=PX[c]; i=bisect.bisect_right(T,t)-1
    return P[i] if i>=0 else None
def last(c):
    b,a=BK[c]; return (b[0][0]+a[0][0])/2 if b and a else at(c,2e9)
out=[]
for r in R:
    if r['type']!='fill' or r['ts']/1000<SINCE: continue
    m=r['market_info']; c=m['condition']; t=r['ts']/1000
    yes=r['asset']==m['yes']; buy=r['side']=='BUY'; p=r['price_u']/1e6; py=p if yes else 1-p; s=1 if yes==buy else -1
    row=dict(bot=r['bot_id'],t=t,c=c,slug=m['slug'],q=m['question'],ev=m['event'],cause=r['source'],n=r['size_u']/1e6,py=py,s=s,rate=m['rate'],v=m['v'],vol=m['volume'],age=(t-m['created'])/3600,word=bool(WORDS.search(m['question'])),buy=buy)
    for name,dt in (('m-10',-600),('m-2',-120),('m-1',-61),('m1',60),('m5',300),('m10',600),('m30',1800),('m60',3600)):
        q=at(c,t+dt) if t+dt<=now+200 else None; row[name]=np.nan if q is None else 100*s*(q-py)
    row['end']=100*s*(last(c)-py)
    out.append(row)
F=pd.DataFrame(out); print(len(F),'fills')
cols=['m-10','m-2','m-1','m1','m5','m10','m30','m60','end']
w=lambda g: pd.Series({c:(g[c]*g.n)[g[c].notna()].sum()/max(g.n[g[c].notna()].sum(),1e-9) for c in cols}|{'fills':len(g),'markets':g.slug.nunique(),'shares':g.n.sum(),'usd':(g.n*g.end).sum()/100})
pd.set_option('display.width',230,'display.max_colwidth',100)
print('\nprice against ours, cents a share in our favour, minutes before and after; end = middle of the book at 21:45')
for k in ('cause','word','bot'): print(F.groupby(k).apply(w,include_groups=False).round(2).to_string()); 
print(w(F).round(2).to_frame().T.to_string())
F['usd']=F.n*F.end/100
g=F.groupby('q').agg(usd=('usd','sum'),fills=('n','size'),bots=('bot','nunique'),shares=('n','sum'),age=('age','min'),vol=('vol','first'),rate=('rate','first'),v=('v','first')).sort_values('usd'); print(g.head(25).round(2).to_string()); print(g.tail(8).round(2).to_string())
g=F.groupby('ev').usd.sum().sort_values(); print(g.head(12).round(1).to_string()); print('sum',g.sum().round(1))

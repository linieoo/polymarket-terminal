"""Rules for staying away, on the past week: net = pay x time in the book - losses, hardest case and all jumps.   PYTHONPATH=<repo>/src stayaway.py DIR(pastfarm) SHARES BACK"""
import sys, math, bisect, collections, itertools, multiprocessing as mp
from pathlib import Path
import gzrows, numpy as np, pandas as pd
from pastfarmsim import markets, Prices, DAY
from polysim.rewards import RewardBot, WORDS
D=Path(sys.argv[1]); N,BACK,MOST=float(sys.argv[2]),float(sys.argv[3]),2
ms=markets(D); tr={r['c']:r['x'] for r in gzrows.rows(D/'trades.jsonl.gz')}
bot=RewardBot.make('x',usd=N,back=BACK,mid_min=.1,words=1,end_h=0)
RULES=[dict(thr=t,win=w,pause=p,day=d) for t,w,p,d in ([(.04,900,3600,9),(.04,900,3600,.12),(.04,3600,3600,9),(.04,3600,3600,.12),(.04,3600,3600,.16),(.04,3600,3600,.08),(.05,3600,3600,.12),(.04,1800,3600,.12),(.04,3600,7200,.12)])]
def one(r):
    c,m=r['c'],ms[r['c']]
    if len(r['px'])<2: return []
    px=Prices(r['px']); first,last=px.t[0]+DAY,px.t[-1]-21600
    if m['end']: last=min(last,m['end']-96*3600)
    if last-first<6*3600: return []
    pay=bot.expects(m['pool'],m['book']) if N>=m['min'] else 0.
    if pay<=0: return []
    tick=.001 if any(abs(q*100-round(q*100))>1e-6 for q,_ in m['book'].bids[:20]+m['book'].asks[:20]) else .01
    d=BACK*m['v']; trades=[y for y in tr.get(c,[]) if y[0]>=first]
    ev={'all':sorted([*trades,*((t-.001,None,p,0.) for t,p in zip(px.t[1:],px.p[1:]) if t>=first)],key=lambda x:x[0])}
    ts=np.array(px.t); ps=np.array(px.p)
    grid=np.arange(first,last,600.); gi=np.searchsorted(ts,grid,'right')-1; gp=ps[gi]; gd=np.abs(gp-ps[np.maximum(np.searchsorted(ts,grid-DAY,'right')-1,0)])
    out=[]
    for k,R in enumerate(RULES):
        # when is the price quiet? every minute with a change is checked
        quiet=[]  # intervals
        q=0.; j0=0
        for t in {int(t)//60*60+60 for t in px.t if t>=first-R['win']}: 
            pass
        times=sorted({int(t)//60*60+60 for t in px.t if first-R['pause']-R['win']<=t<last})
        for t in times:
            if px.moved(t,R['win'])>=R['thr']-1e-9:
                if quiet and t<=quiet[-1][1]: quiet[-1][1]=t+R['pause']
                else: quiet.append([t,t+R['pause']])
        qs=[a for a,_ in quiet]; qe=[b for _,b in quiet]
        def ok(t,p=None):
            i=bisect.bisect_right(qs,t)-1
            if i>=0 and t<qe[i]: return False
            a=px.at(t-60); 
            if a is None or not .1<=a<=.9: return False
            b=px.at(t-60-DAY)
            return b is None or abs(a-b)<=R['day']+1e-9
        gok=np.array([ok(t) for t in grid[::1]]); frac=gok.mean()
        for case in ('all','worst'):
            pos=0.; minute=None; quote=None; left=None; loss=0.; sh=0.
            for t,up,p,size in ev['all']:
                if t>=last: break
                mm=int(t)//60
                if mm!=minute:
                    minute=mm; now=mm*60; mid=px.at(now-60)
                    quote=None if mid is None or not ok(now) else (math.floor((mid-d)/tick+1e-6)*tick,math.ceil((mid+d)/tick-1e-6)*tick)
                    left=[min(N,max(0.,MOST*N-pos)),min(N,max(0.,MOST*N+pos))]
                if quote is None: continue
                if up is None:
                    for side,o in enumerate(quote):
                        if 0<o<1 and left[side]>=.01 and (p<=o+1e-6 if side==0 else p>=o-1e-6) and (case=='all' or (px.at(t+21600)-o)*(-1 if side else 1)<0):
                            got,left[side]=left[side],0.; pos+=-got if side else got; loss-=got*(1 if side==0 else -1)*(px.at(t+21600)-o); sh+=got
                    continue
                o=quote[1] if up else quote[0]; beyond=(p-o)*(1 if up else -1)
                if beyond<-1e-6 or not 0<o<1: continue
                got=min(size*(1. if beyond>1e-6 else .5),left[1 if up else 0])
                if got>=.01: left[1 if up else 0]-=got; pos+=-got if up else got; loss-=got*(-1 if up else 1)*(px.at(t+21600)-o); sh+=got
            out.append((c,k,case,pay,frac,(last-first)/DAY,loss,sh))
    return out
if __name__=='__main__':
    with mp.Pool(4) as P: res=[x for y in P.imap_unordered(one,list(gzrows.rows(D/'prices.jsonl.gz')),chunksize=8) for x in y]
    X=pd.DataFrame(res,columns='c k case pay frac days loss sh'.split()); X['w']=X.days; X['P']=X.pay*X.frac*X.days
    for lo in (0,1,2):
        Y=X[X.pay>=lo]; print(f'\n{N:.0f} shares at {BACK} of v; markets that pay {lo} dollars or more: {Y.c.nunique()}; dollars per market and day')
        for k,R in enumerate(RULES):
            y=Y[Y.k==k]; a,b=y[y.case=='all'],y[y.case=='worst']; D_=a.days.sum()
            print(f"stop after {100*R['thr']:4.0f}c in {R['win']//60:3d} min for {R['pause']//3600} h, day change <= {100*R['day']:4.0f}c | in the book {100*(a.frac*a.days).sum()/D_:5.1f}% | pay {a.P.sum()/D_:5.2f} | loss all {a.loss.sum()/D_:5.2f} worst {b.loss.sum()/D_:5.2f} | net all {(a.P.sum()-a.loss.sum())/D_:5.2f} worst {(b.P.sum()-b.loss.sum())/D_:5.2f}")

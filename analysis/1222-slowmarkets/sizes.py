"""Which order size and distance pays best once markets are a day old? The bots' rules of 23 Dec on the past week; the K markets that pay most, dollars a day all together: pay x time in the book - losses, all jumps and hardest case. Then: from which promise on is a market worth it, if only a share of the promise is paid and the truth lies between the two cases?   PYTHONPATH=<repo>/src sizes.py DIR(pastfarm)"""
import sys, math, bisect, collections, itertools, multiprocessing as mp
from pathlib import Path
import gzrows, numpy as np, pandas as pd
from pastfarmsim import markets, Prices, DAY
from polysim.rewards import RewardBot, WORDS, seconds
D=Path(sys.argv[1]); MOST=2
CASES=[(n,k) for n in (25,50,100,200) for k in (.1,.2,.3,.4,.5)]
ms=markets(D); tr={r['c']:r['x'] for r in gzrows.rows(D/'trades.jsonl.gz')}
BOTS={(n,k):RewardBot.make('x',usd=n,back=k,mid_min=.1,words=0,end_h=0) for n,k in CASES}
H=3600
RULES=[dict(thr=.04,win=1800,pause=3600,day=.12,lo=24*H,hi=1e12)]
def one(r): return [x for n,k in CASES for x in run(r,n,k)]
def run(r,N,BACK):
    bot=BOTS[N,BACK]
    c,m=r['c'],ms[r['c']]
    if len(r['px'])<2: return []
    px=Prices(r['px']); made=seconds(m.get('created')); first,last=px.t[0]+600,px.t[-1]-21600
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
            if a is None or not .1<=a<=.9 or not R['lo']<=t-made<R['hi']: return False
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
            out.append((c,N,BACK,case,pay,frac,(last-first)/DAY,loss,sh,m['v']))
    return out
if __name__=='__main__':
    with mp.Pool(4) as P: res=[x for y in P.imap_unordered(one,list(gzrows.rows(D/'prices.jsonl.gz')),chunksize=8) for x in y]
    X=pd.DataFrame(res,columns='c n back case pay frac days loss sh v'.split()); X.to_pickle('/tmp/sizes.pkl')
    X=X[X.frac*X.days>.25]  # in the book for six hours or more
    X['pd']=X.pay; X['ld']=X.loss/(X.frac*X.days); X['sd']=X.sh/(X.frac*X.days)
    print('per day in the book, the K best paying markets together: pay | loss all jumps | hardest case | net all | net hardest | shares filled')
    for (n,k),y in X.groupby(['n','back']):
        a,b=y[y.case=='all'].set_index('c'),y[y.case=='worst'].set_index('c'); o=a.sort_values('pay',ascending=False).index; line=f'{n:4.0f} shares at {100*k:2.0f}% of v, {len(o):4d} markets'
        for K in (36,75,150): i=o[:K]; line+=f' | top {K:3d}: {a.pd[i].sum():5.0f} {a.ld[i].sum():5.0f} {b.ld[i].sum():5.0f} net {a.pd[i].sum()-a.ld[i].sum():5.0f} {a.pd[i].sum()-b.ld[i].sum():6.0f} sh {a.sd[i].sum():6.0f}'
        print(line,flush=True)
    print('net of all markets that promise at least that much a day: share of the promise paid, weight of the hardest case')
    for (n,k),y in X[(X.n<=100)&X.back.between(.15,.45)].groupby(['n','back']):
        a,b=y[y.case=='all'].set_index('c'),y[y.case=='worst'].set_index('c')
        for cut in (1,2,3,4,5,6,8,10,15): i=a.index[a.pay>=cut]; P,A,W=a.pay[i].sum(),a.ld[i].sum(),b.ld[i].sum(); print(f'{n:4.0f} shares at {100*k:2.0f}% of v, >= ${cut:2d}: {len(i):3d} markets',' '.join(f'| {f:.2f},{w:.1f}: {f*P-(1-w)*A-w*W:6.0f}' for f in (.75,.5) for w in (0,.5,1)),flush=True)

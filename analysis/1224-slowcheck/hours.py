"""Do reward orders lose at certain hours of the day? The bots' rules of today on the past week, loss by the hour in New York.   PYTHONPATH=src:1222-slowmarkets hours.py DIR(pastfarm) SHARES BACK PAYMIN"""
import sys, math, bisect, multiprocessing as mp
from pathlib import Path
import gzrows, numpy as np, pandas as pd
from pastfarmsim import markets, Prices, DAY
from polysim.rewards import RewardBot, seconds
D=Path(sys.argv[1]); N,BACK,PMIN,MOST=float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),2
ms=markets(D); tr={r['c']:r['x'] for r in gzrows.rows(D/'trades.jsonl.gz')}
bot=RewardBot.make('x',usd=N,back=BACK,mid_min=.1,words=0,end_h=0); H=3600
R=dict(thr=.04,win=1800,pause=3600,day=.12,lo=24*H,hi=1e9)
hr=lambda t:int(t/3600-5)%24
def one(r):
    c,m=r['c'],ms[r['c']]
    if len(r['px'])<2: return []
    px=Prices(r['px']); made=seconds(m.get('created')); first,last=px.t[0]+600,px.t[-1]-21600
    if m['end']: last=min(last,m['end']-96*3600)
    if last-first<6*3600: return []
    pay=bot.expects(m['pool'],m['book']) if N>=m['min'] else 0.
    if pay<PMIN: return []
    tick=.001 if any(abs(q*100-round(q*100))>1e-6 for q,_ in m['book'].bids[:20]+m['book'].asks[:20]) else .01
    d=BACK*m['v']; trades=[y for y in tr.get(c,[]) if y[0]>=first]
    ev=sorted([*trades,*((t-.001,None,p,0.) for t,p in zip(px.t[1:],px.p[1:]) if t>=first)],key=lambda x:x[0])
    quiet=[]
    for t in sorted({int(t)//60*60+60 for t in px.t if first-R['pause']-R['win']<=t<last}):
        if px.moved(t,R['win'])>=R['thr']-1e-9:
            if quiet and t<=quiet[-1][1]: quiet[-1][1]=t+R['pause']
            else: quiet.append([t,t+R['pause']])
    qs=[a for a,_ in quiet]; qe=[b for _,b in quiet]
    def ok(t):
        i=bisect.bisect_right(qs,t)-1
        if i>=0 and t<qe[i]: return False
        a=px.at(t-60)
        if a is None or not .1<=a<=.9 or not R['lo']<=t-made<R['hi']: return False
        b=px.at(t-60-DAY)
        return b is None or abs(a-b)<=R['day']+1e-9
    out=[(c,'time',hr(t),1/6 if ok(t) else 0.,pay/144 if ok(t) else 0.,t) for t in np.arange(first,last,600.)]
    for case in ('all','worst','trades'):
        pos=0.; minute=None; quote=None; left=None
        for t,up,p,size in ev:
            if t>=last: break
            mm=int(t)//60
            if mm!=minute:
                minute=mm; now=mm*60; mid=px.at(now-60)
                quote=None if mid is None or not ok(now) else (math.floor((mid-d)/tick+1e-6)*tick,math.ceil((mid+d)/tick-1e-6)*tick)
                left=[min(N,max(0.,MOST*N-pos)),min(N,max(0.,MOST*N+pos))]
            if quote is None: continue
            if up is None:
                if case=='trades': continue
                for side,o in enumerate(quote):
                    if 0<o<1 and left[side]>=.01 and (p<=o+1e-6 if side==0 else p>=o-1e-6) and (case=='all' or (px.at(t+21600)-o)*(-1 if side else 1)<0):
                        got,left[side]=left[side],0.; pos+=-got if side else got; out.append((c,case,hr(t),got,-got*(1 if side==0 else -1)*(px.at(t+21600)-o),t))
                continue
            o=quote[1] if up else quote[0]; beyond=(p-o)*(1 if up else -1)
            if beyond<-1e-6 or not 0<o<1: continue
            got=min(size*(1. if beyond>1e-6 else .5),left[1 if up else 0])
            if got>=.01: left[1 if up else 0]-=got; pos+=-got if up else got; out.append((c,case,hr(t),got,-got*(-1 if up else 1)*(px.at(t+21600)-o),t))
    return out
if __name__=='__main__':
    with mp.Pool(4) as P: res=[x for y in P.imap_unordered(one,list(gzrows.rows(D/'prices.jsonl.gz')),chunksize=8) for x in y]
    X=pd.DataFrame(res,columns='c what h a b t'.split()); X.to_pickle('hours.pkl'); T=X[X.what=='time']
    print(f'{N:.0f} shares at {BACK} of v, promise {PMIN}+ a day: {T.c.nunique()} markets, {T.a.sum()/24:.0f} market days in the book, pay promised {T.b.sum():.0f}')
    print('NY hour | market days | promised | loss by trades alone, all jumps, hardest | a day in the book: promise, trades, all, hardest | shares a day')
    for lo in range(0,24,2):
        t=T[T.h.between(lo,lo+1)]; d_=t.a.sum()/24; y={k:X[(X.what==k)&X.h.between(lo,lo+1)] for k in ('trades','all','worst')}
        print(f'{lo:2d}-{lo+2:2d} | {d_:6.1f} | {t.b.sum():6.0f} | '+' '.join(f'{v.b.sum():7.1f}' for v in y.values())+' | '+f'{t.b.sum()/d_:5.2f} '+' '.join(f'{v.b.sum()/d_:6.2f}' for v in y.values())+f" | {y['trades'].a.sum()/d_:5.1f} {y['all'].a.sum()/d_:5.1f}")
    X['wd']=pd.to_datetime(X.t-5*3600,unit='s').dt.strftime('%m-%d %a')
    for w,g in X.groupby('wd'):
        t=g[g.what=='time']; d_=t.a.sum()/24
        if d_>3: print(w,f'{d_:6.1f} market days, promise {t.b.sum()/d_:5.2f}, '+' '.join(f"{k} {g[g.what==k].b.sum()/d_:6.2f}" for k in ('trades','all','worst')))

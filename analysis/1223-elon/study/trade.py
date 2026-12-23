"""Buy what the model says is too cheap, hold to the end. One buy per bucket and side per market, $20 each."""
import sys; from versus import *
MAXSH=200
def buys(R,th,rel=0.,left=(1,400),price=(.0,1.),w=1.,side='both',every=None,stake=20.):
    """th: model less cost in cents a share needed; rel: and that share of the price; w: weight of the model against the market"""
    done={}; out=[]
    for x in R:
        if not left[0]<=x['left']<left[1]: continue
        m=x['m']; q=w*x['p']+(1-w)*m/m.sum(); h=half_spread(m)
        for i in range(len(m)):
            if not x['fresh'][i]: continue
            for sd in ('yes','no'):
                if side!='both' and sd!=side: continue
                if sd=='yes': c=m[i]+h[i]; f=q[i]
                else: c=1-m[i]+h[i]; f=1-q[i]
                if not price[0]<=c<=price[1] or c>=.995 or c<=.001: continue
                c2=c+fee(c)
                if f-c2<max(th,rel*c2): continue
                k=(x['slug'],i,sd)
                if k in done and (every is None or x['now']-done[k]<every*3600): continue
                # paid: the worse of the price now and two steps later, and only if it is still a bargain then
                l=x['later'][i]; hl=float(half_spread(l)); c3=(l+hl) if sd=='yes' else (1-l+hl); c3=max(c,c3); c2=c3+fee(c3)
                if f-c2<max(th,rel*c2)*.5: continue
                done[k]=x['now']; won=(i==x['w'])==(sd=='yes'); sh=min(stake/c2,MAXSH)
                out.append(dict(slug=x['slug'],b=x['b'],a=x['a'],cost=sh*c2,left=x['left'],c=c2,f=f,sd=sd,won=won,pnl=sh*(won-c2),sh=sh,edge=f-c2,days=x['days']))
    return out
def say(name,B):
    if not B: print(f'{name:46s} nothing'); return
    ev={}; wk={}
    for b in B: ev[b['slug']]=ev.get(b['slug'],0)+b['pnl']; k=int((b['b']-4*86400)//(7*86400)); wk[k]=wk.get(k,0)+b['pnl']
    v=np.array(list(ev.values())); u=np.array(list(wk.values())); cost=sum(b.get('cost',20) for b in B); pnl=v.sum()
    t=lambda z: z.mean()/(z.std(ddof=1)/math.sqrt(len(z))) if len(z)>2 else np.nan
    print(f'{name:46s} {len(B):5d} buys {len(ev):3d} markets  {pnl:8.0f}$ = {pnl/cost*100:6.1f}%  won {np.mean([b["won"] for b in B])*100:3.0f}% (model said {np.mean([b["f"] for b in B])*100:3.0f}, paid {np.mean([b["c"] for b in B])*100:3.0f})  t market {t(v):5.2f} week {t(u):5.2f}  best market {v.max():6.0f}  worst {v.min():6.0f}')
if __name__=='__main__':
    m=Model(T); R=rows(m)
    for th in (.01,.02,.03,.05,.08): say(f'edge {th*100:.0f}c',buys(R,th))
    for w in (.5,.75): 
        for th in (.01,.02,.03): say(f'weight {w} edge {th*100:.0f}c',buys(R,th,w=w))
    for sd in ('yes','no'): say(f'edge 3c only {sd}',buys(R,.03,side=sd))
    for l in ((1,6),(6,12),(12,24),(24,48),(48,96),(96,170)): say(f'edge 3c bought {l[0]}-{l[1]} h before the end',buys(R,.03,left=l))
    for p in ((0,.05),(.05,.15),(.15,.35),(.35,.65),(.65,.9),(.9,1)): say(f'edge 1c+10% cost {p[0]}-{p[1]}',buys(R,.01,rel=.1,price=p))
    for d in ((0,3),(5,9)): say(f'edge 3c markets of {d[0]}-{d[1]} days',[b for b in buys(R,.03) if d[0]<=b['days']<d[1]])

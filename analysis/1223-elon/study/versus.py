"""Model against the market on past markets: log score by hours left, and what buying the model's bargains would have paid.
Prices are the recorded middles (5-minute steps); a buy costs middle + half the usual spread + 1% x p x (1-p)."""
import sys; from load import *; from model import *
P=posts(); T=np.array([p[0] for p in P]); I=np.array([p[1] for p in P]); I=np.where((I-T>3600)&(T<ts('2026-01-01T00:00:00Z')),T+300,I)  # late 2025: imported again later
E=events(); 
def half_spread(p): return np.where(p<.05,.0025,np.where(p<.1,.0045,np.where(p<.25,.006,.0105)))
fee=lambda p:.01*p*(1-p)
STEP={}; SUM=(.94,1.10)
def lively(xy,now,h=13):
    """has this bucket's price moved in the last hours (a price between 3 and 97 cents that never moves is an old one)"""
    if xy is None: return False
    x,y=xy; i=np.searchsorted(x,now,'right'); j=np.searchsorted(x,now-h*3600); 
    return i-j>=2 and (np.ptp(y[j:i])>0 or not .03<y[i-1]<.97)
def clean(a,bs):
    """data-api ends every answer (15 days at most) with today's price, the result: drop points off the regular steps, and the very last one"""
    if len(a)<2: return a
    a=a[np.r_[True,np.diff(a[:,0])>=0]]; off=np.abs((a[:,0]-np.round(a[:,0]/bs)*bs))>1; k=~off; k[0]=True; k[-1]=False
    return a[k] if k.sum() else a[:1]
def grid(slug):
    q=prices(slug)
    if not q: return None
    out={}; STEP[slug]=next((v['bucket_s'] for v in q.values() if v.get('bucket_s')),300)
    for k,v in q.items(): 
        if v.get('points'): a=clean(np.array(v['points'],float),v.get('bucket_s') or 300); out[k]=(a[:,0],a[:,1])
    return out
def mids(g,names,now,old=2*3600):
    """middle of the last three points (single wrong prints happen, mostly at the minute a count starts)"""
    r=[]
    for n in names:
        if n not in g: r.append(np.nan); continue
        x,y=g[n]; i=np.searchsorted(x,now,'right'); r.append((np.median(y[max(0,i-3):i]) if x[min(i,len(x)-1)]-x[0]<3600*1e9 and (len(x)<3 or np.median(np.diff(x[-50:]))<3600) else y[i-1]) if i and (y[i-1]<.02 or x[i-1]>now-max(old,4*np.median(np.diff(x[-50:])) if len(x)>2 else old)) else np.nan)
    return np.array(r)
def rows(model,step=2*3600,pre=0,lag=None,first=20*86400,sel=None,since=None,until=None):
    """lag=None: the counter as it was (importedAt); a number: a counter that many seconds behind the post"""
    seen=I if lag is None else T+lag
    order=np.argsort(seen); out=[]
    for s,e in sorted(E.items(),key=lambda x:x[1]['b']):
        if e['a'] is None or (sel and not sel(e)): continue
        if (since and e['b']<ts(since+'T00:00:00Z')) or (until and e['b']>=ts(until+'T00:00:00Z')): continue
        w=[i for i,b in enumerate(e['bins']) if b[2]==1.0]
        if len(w)!=1 or e['a']<T[0]+first: continue
        n=((T>=e['a'])&(T<e['b'])).sum(); lo,hi=e['bins'][w[0]][0]
        if not lo<=n<=hi: continue
        g=grid(s)
        if not g: continue
        names=[b[1] for b in e['bins']]; bins=[b[0] for b in e['bins']]
        big=STEP[s]>=3600                                 # old markets: one exact price every 3 hours, take those moments
        ticks=np.unique(np.concatenate([x for x,_ in g.values()])) if big else None
        for now in (ticks[(ticks>=e['a']-pre*3600)&(ticks<e['b']-600)] if big else np.arange(e['a']-pre*3600+1800,e['b']-600,step)):
            c=int(((T>=e['a'])&(T<e['b'])&(seen<=now)).sum())
            m=mids(g,names,now); later=mids(g,names,now+(600 if not big else 0))
            if not SUM[0]<=np.nansum(m)<=SUM[1]: continue          # buckets missing or prices of different moments
            fresh=np.array([lively(g.get(n),now) for n in names])
            p,_,mu,phi=model.buckets(now,e['a'],e['b'],bins,seen=c)
            out.append(dict(slug=s,fresh=fresh,later=np.nan_to_num(later,nan=.0005),a=e['a'],b=e['b'],now=now,left=(e['b']-now)/3600,p=p,m=np.nan_to_num(m,nan=.0005),w=w[0],bins=bins,n=c,mu=mu,days=(e['b']-e['a'])/86400))
    return out
def logs(R,mix=None):
    """log score of the winner: model, market (normalised), by hours left"""
    H=[(0,3),(3,6),(6,12),(12,24),(24,48),(48,96),(96,168),(168,400)]; res=[]
    for lo,hi in H:
        r=[x for x in R if lo<=x['left']<hi]
        if not r: continue
        a=np.array([math.log(max(x['p'][x['w']],1e-4)) for x in r]); b=np.array([math.log(max(x['m'][x['w']]/x['m'].sum(),1e-4)) for x in r])
        ev={}; 
        for x,d in zip(r,a-b): ev.setdefault(x['slug'],[]).append(d)
        d=np.array([np.mean(v) for v in ev.values()]); res.append((lo,hi,len(ev),a.mean(),b.mean(),d.mean(),d.std(ddof=1)/math.sqrt(len(d)) if len(d)>1 else np.nan))
        print(f'{lo:3d}-{hi:3d} h left: {len(ev):3d} markets  model {a.mean():7.3f}  market {b.mean():7.3f}  model better by {d.mean():6.3f} (+-{res[-1][-1]:.3f})')
    return res
if __name__=='__main__':
    m=Model(T)
    for nm,sel in (('all',None),('2-day',lambda e:e['b']-e['a']<3*86400),('7-day',lambda e:e['b']-e['a']>5*86400)):
        R=rows(m,sel=sel); print(nm,len(R)); logs(R)

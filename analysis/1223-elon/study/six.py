"""A third test: the same rule on the past markets of six more accounts, seen for the first time. The spread of the number of posts is fitted
month by month on each account's own posts before that month (never on prices). Twice (three times) Musk's half spreads, the counter as late as it was.
  WHO=handle python six.py make     then     python six.py show"""
import sys, os, math, pickle
HANDLES=('WhiteHouse','khamenei_ir','tedcruz','cz_binance','ZelenskyyUa','NYCMayor')
if sys.argv[1]=='make':
    from rules import *; from scipy.special import gammaln; from scipy.optimize import minimize
    gap=np.where(np.diff(T)>12*86400)[0] if WHO!="khamenei_ir" else []
    if len(gap): T=T[gap[-1]+1:]; I=I[-len(T):]; import versus; versus.T=T; versus.I=I
    T0=T[0]; days=(T[-1]-T0)/86400
    def table(H,step):
        out=[]
        m0=Model(T,half=6.,prior=len(T)/days,prior_w=.3)
        for now in np.arange(T0+10*86400,T[-1]-H*3600,step):
            c=m0.clock(now); u=T[T<now]; m0.p['prior']=len(u)/max((now-T0)/86400,1); x=c.exposure(now,now+H*3600)
            out.append([now,x,np.searchsorted(T,now+H*3600)-np.searchsorted(T,now),math.log(m0.level(now))])
        return np.array(out)
    DD={H:table(H,max(7200,H*1200)) for H in (12,24,48,96,168)}
    def ll(p,D):
        a,c=np.exp(p[:2]); mu=np.exp(D[:,3]+np.log(D[:,1])+p[2]); r=1/(a/D[:,1]+c); y=D[:,2]
        return gammaln(r+y)-gammaln(y+1)-gammaln(r)+r*np.log(r/(r+mu))+y*np.log(mu/(r+mu))
    def fit(lim):
        f=lambda p:-sum(ll(p,D[D[:,0]<lim-H*3600]).mean() for H,D in DD.items() if (D[:,0]<lim-H*3600).sum()>5)+.02*((p[0]-math.log(.25))**2+(p[1]-math.log(.07))**2)+.5*p[2]**2
        return minimize(f,[math.log(.25),math.log(.07),0.],method='Nelder-Mead',options=dict(maxiter=300)).x
    R=[]; ms=[f'2026-{i:02d}-01' for i in range(2,13)]
    for a,b in zip(ms[:-1],ms[1:]):
        lim=ts(a+'T00:00:00Z')
        if lim<T0+24*86400: continue
        p=fit(lim); u=T[T<lim]; mt=Model(T,a=math.exp(p[0]),c=math.exp(p[1]),half=6.,shift=p[2],prior=len(u)/((lim-T0)/86400)); r=rows(mt,first=21*86400,pre=60,since=a,until=b); R+=r
        print(WHO,a,'a %.2f c %.3f shift %.2f'%(math.exp(p[0]),math.exp(p[1]),p[2]),'a day %.1f'%mt.p['prior'],len({x['slug'] for x in r}),'markets',len(r),'moments',flush=True)
    for x in R: x['who']=WHO
    pickle.dump(R,open(f'/tmp/six-{WHO}.pkl','wb'))
else:
    import rules; from rules import *
    base={-2:(.0045,.009,.011,.05),-1:(.0025,.0055,.009,.015),0:(.0015,.0045,.006,.0105)}; A={h:pickle.load(open(f'/tmp/six-{h}.pkl','rb')) for h in HANDLES if os.path.exists(f'/tmp/six-{h}.pkl')}
    R=[x for v in A.values() for x in v]; print(len({x['slug'] for x in R}),'markets',len(R),'moments'); print('model against market, while the count runs'); logs([x for x in R if x['now']>=x['a']])
    def line(nm,B):
        wk={}; ev={}
        for b in B: k=int((b['b']-ts('2026-01-05T05:00:00Z'))//(7*86400)); wk[k]=wk.get(k,0)+b['pnl']; ev[b['slug']]=ev.get(b['slug'],0)+b['pnl']
        if not B: print(f'{nm:44s} nothing'); return
        u=np.array([wk.get(i,0) for i in range(min(wk),max(wk)+1)]); v=np.array(list(ev.values())); c=sum(b['cost'] for b in B); t=lambda z: z.mean()/(z.std(ddof=1)/math.sqrt(len(z))) if len(z)>2 else np.nan
        print(f"{nm:44s} {len(B):5d} buys {len(ev):3d} markets {u.sum():7.0f}$ = {u.sum()/c*100:6.1f}% of the money, {u.mean():6.1f}$ a week, t by week {t(u):5.2f}, by market {t(v):5.2f}, weeks up {np.mean(u>0)*100:3.0f}%, worst {u.min():5.0f}, best market {v.max():5.0f}, thirds {' '.join(f'{x.sum():6.0f}' for x in np.array_split(u,3))}",flush=True)
    for k in (2.,3.):
        rules.HS={a:tuple(k*x for x in v) for a,v in base.items()}; print(f'--- {k:.0f} x the spreads')
        for nm,kw in (('t1: 3c',{}),('5c',dict(th=.05)),('t2: half, 2c',dict(w=.5,th=.02)),('t3: sold at +5c',dict(out=.05)),('t4: yes, 1c + 25%',dict(th=.01,rel=.25,side='yes')),('only no, 3c',dict(side='no')),('nothing under 10c',dict(pmin=.1))): line(nm,run(R,**kw))
        for h,r in A.items(): line(f'   {h}: 3c',run(r)); 
        for h,r in A.items(): line(f'   {h}: half, 2c',run(r,w=.5,th=.02))

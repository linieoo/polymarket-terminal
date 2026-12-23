"""Rules for the bot on all 13 months: weight of the model, needed edge, how long before the start, sell at fair or hold, several buys, size by edge.
Spreads by phase as measured in the live books; the counter without its rare outages (the bot stops when the counter's last sync is old)."""
import sys,pickle; from bytime import *
HS={-2:(.0045,.009,.011,.05),-1:(.0025,.0055,.009,.015),0:(.0015,.0045,.006,.0105)}       # half spread by price class: >24 h before, <24 h before, running
def hs(m,now,a):
    c=HS[-2 if now<a-86400 else -1 if now<a else 0]; return np.where(m<.03,c[0],np.where(m<.1,c[1],np.where(m<.25,c[2],np.where(m<.75,c[3],c[2]))))
def run(R,th=.03,w=1.,pre=36,stop=1,maxbuys=1,again=12,out=None,stake=20.,kelly=False,rel=0.,days=(0,40),side='both',pmin=.0,evcap=1e9):
    pos={}; done=[]; bys={}
    for x in R:
        if not days[0]<=x['days']<days[1] or x['now']<x['a']-pre*3600 or x['left']<stop: continue
        m=x['m']; q=w*x['p']+(1-w)*m/m.sum(); h=hs(m,x['now'],x['a']); spent=bys.setdefault(x['slug'],[0.])
        for i in range(len(m)):
            for sd in ('yes','no'):
                k=(x['slug'],i,sd); f=q[i] if sd=='yes' else 1-q[i]; mid=m[i] if sd=='yes' else 1-m[i]; po=pos.get(k)
                if out is not None and po and x['fresh'][i]:
                    b=mid-h[i]
                    if .001<b<.999 and b-fee(b)>=f+out:
                        for (sh,c2,l,e) in po['lots']: done.append(dict(slug=x['slug'],b=x['b'],cost=sh*c2,pnl=sh*(b-fee(b)-c2),won=b,f=e,c=c2,sd=sd,days=x['days'],held=(x['now']-l)/3600))
                        po['lots']=[]; continue
                if side!='both' and sd!=side or not x['fresh'][i]: continue
                c=mid+h[i]
                if c>=.995 or c<=max(.001,pmin): continue
                c2=c+fee(c)
                if f-c2<max(th,rel*c2): continue
                if po and (po['n']>=maxbuys or x['now']-po['last']<again*3600): continue
                usd=stake*(min(3.,(f-c2)/(1-c2)/.05) if kelly else 1.); usd=min(usd,evcap-spent[0])
                if usd<2: continue
                sh=min(usd/c2,200*usd/20); spent[0]+=sh*c2
                po=pos.setdefault(k,dict(lots=[],n=0,last=0,w=x['w'],b=x['b'],days=x['days'])); po['lots'].append((sh,c2,x['now'],f)); po['n']+=1; po['last']=x['now']
    for (s,i,sd),po in pos.items():
        for (sh,c2,l,e) in po['lots']: won=(i==po['w'])==(sd=='yes'); done.append(dict(slug=s,b=po['b'],cost=sh*c2,pnl=sh*(won-c2),won=won,f=e,c=c2,sd=sd,days=po['days'],held=(po['b']-l)/3600))
    return done
def brief(nm,B):
    wk={}; k0=ts('2025-11-03T05:00:00Z')
    for b in B: wk[int((b['b']-k0)//(7*86400))]=wk.get(int((b['b']-k0)//(7*86400)),0)+b['pnl']
    n=int((T[-1]-k0)//(7*86400)); u=np.array([wk.get(i,0) for i in range(min(wk),max(wk)+1)]); c=sum(b['cost'] for b in B); q=np.array_split(u,5)
    print(f"{nm:52s} {len(B):5d} buys {u.sum():7.0f}$ = {u.sum()/c*100:5.1f}% of money, {u.mean():6.1f}$ a week, t {u.mean()/(u.std(ddof=1)/math.sqrt(len(u))):5.2f}, weeks up {np.mean(u>0)*100:3.0f}%, worst week {u.min():6.0f}, by fifth {' '.join(f'{x.sum():6.0f}' for x in q)}",flush=True)
F='/tmp/elonrows2.pkl'
if __name__=='__main__':
    if sys.argv[1]=='make': pickle.dump(rows(m,first=14*86400,pre=60,lag=300),open(F,'wb')); sys.exit()
    R=pickle.load(open(F,'rb')); g=sys.argv[1]
    if g=='a':
        brief('model alone, 3c, from 36 h before',run(R))
        for th in (.02,.04,.05,.07): brief(f'  {th*100:.0f}c',run(R,th=th))
        for w in (.75,.5,.35): brief(f'  weight {w}, 2c',run(R,w=w,th=.02)); 
        brief('  weight 0.5, 3c',run(R,w=.5))
        for p in (0,12,24,60): brief(f'  from {p} h before the start',run(R,pre=p))
    if g=='b':
        for s in (3,6,12,24): brief(f'  no buys in the last {s} h',run(R,stop=s))
        for o in (0.,.02,.05): brief(f'  sold at fair +{o*100:.0f}c',run(R,out=o))
        for n,a in ((2,12),(4,12),(4,4)): brief(f'  up to {n} buys, {a} h apart',run(R,maxbuys=n,again=a))
        brief('  size by edge',run(R,kelly=True)); brief('  size by edge, 5c',run(R,kelly=True,th=.05))
    if g=='c':
        for d in ((0,3),(3,10),(10,40)): brief(f'  markets of {d[0]}-{d[1]} days',run(R,days=d))
        brief('  only yes',run(R,side='yes')); brief('  only no',run(R,side='no')); brief('  nothing under 3c',run(R,pmin=.03)); brief('  nothing under 10c',run(R,pmin=.1))
        for r in (.1,.25,.5): brief(f'  edge 2c and {r*100:.0f}% of the price',run(R,th=.02,rel=r))
        brief('  1c and 25%',run(R,th=.01,rel=.25)); brief('  at most $60 a market',run(R,evcap=60)); brief('  at most $120 a market',run(R,evcap=120))

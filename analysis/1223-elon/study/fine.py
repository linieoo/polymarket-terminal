"""The bot as it would really run: a look every 5 minutes with the counter as late as it was (October to mid December). Does it buy into fresh posts?"""
import sys,pickle; from bytime import *; from scipy.special import gammaln
import model as M
def nbf(mu,phi,k):
    r=1/phi; i=np.arange(k+1); return np.exp(gammaln(r+i)-gammaln(i+1)-gammaln(r)+r*math.log(r/(r+mu))+i*math.log(mu/(r+mu)))
M.nb_cdf_table=nbf
OUT='/tmp/fine_%s.pkl'
if sys.argv[1]=='make':
    part=int(sys.argv[2]); ev=sorted(s for s,e in E.items() if e['b'] and e['a'] and e['b']>=ts('2026-10-06T00:00:00Z') and e['b']-e['a']<9*86400); mine=set(ev[part::4]); res={}
    for s in mine:
        e=E[s]; g=grid(s)
        if not g or STEP[s]!=300: continue
        w=[i for i,b in enumerate(e['bins']) if b[2]==1.0]
        if len(w)!=1: continue
        bins=[b[0] for b in e['bins']]; names=[b[1] for b in e['bins']]; tt=np.arange(math.ceil((e['a']-36*3600)/300)*300,e['b']-3600,300.)
        ms=[]
        for n in names:
            if n not in g: ms.append(np.full(len(tt),np.nan)); continue
            x,y=g[n]; i=np.searchsorted(x,tt,'right')-1; v=np.where(i>=0,y[np.maximum(i,0)],np.nan); v[(tt-x[np.maximum(i,0)]>1800)&~(v<.02)]=np.nan; ms.append(v)
        ms=np.array(ms).T; k=(T>=e['a'])&(T<e['b']); imp=np.sort(I[k]); c=np.searchsorted(imp,tt,'right')
        P_=np.array([m.buckets(t,e['a'],e['b'],bins,seen=int(n))[0] for t,n in zip(tt,c)])
        allimp=np.sort(I); last=tt-allimp[np.maximum(np.searchsorted(allimp,tt,'right')-1,0)]          # since the counter showed anything new
        lt=tt-T[np.maximum(np.searchsorted(T,tt,'right')-1,0)]
        res[s]=dict(t=tt,p=P_,m=ms,c=c,w=w[0],a=e['a'],b=e['b'],quiet=last,truequiet=lt,days=(e['b']-e['a'])/86400)
    pickle.dump(res,open(OUT%part,'wb')); print(part,len(res)); sys.exit()
from rules import hs,brief
D_={}; 
for i in range(4): D_.update(pickle.load(open(OUT%i,'rb')))
def sim(th=.03,wait=0,quiet=0,every=1,w=1.,out=None,rel=0.,side='both',stake=20.,maxsh=200,move=None):
    done=[]
    for s,d in D_.items():
        n=len(d['t']); pos={}; ok=np.zeros((d['p'].shape[1],2),int)
        for j in range(0,n,every):
            x=d['m'][j]; sm=np.nansum(x)
            if not .94<=sm<=1.1: ok[:]=0; continue
            q=w*d['p'][j]+(1-w)*x/sm; h=hs(np.nan_to_num(x),d['t'][j],d['a'])
            for sd in (0,1):
                if side=='yes' and sd: continue
                mid=x if sd==0 else 1-x; f=q if sd==0 else 1-q; c=mid+h; c2=c+fee(c); e=f-c2
                good=(e>=np.maximum(th,rel*c2))&(c<.995)&(c>.001)&~np.isnan(x); ok[:,sd]=np.where(good,ok[:,sd]+every,0)
                if quiet and d['quiet'][j]<quiet*60: continue
                for i in np.nonzero(good&(ok[:,sd]*5>wait))[0]:
                    if (i,sd) in pos: continue
                    if move and j>=2 and abs(x[i]-d['m'][j-2][i])>move: continue
                    sh=min(stake/c2[i],maxsh); pos[i,sd]=[sh,c2[i],d['t'][j],f[i],None]
                if out is not None:
                    b=mid-h; b=b-fee(b)
                    for (i,z),v in pos.items():
                        if z==sd and v[4] is None and not np.isnan(b[i]) and b[i]>=f[i]+out and d['t'][j]>v[2]: v[4]=b[i]
        for (i,sd),(sh,c2,t,f,sold) in pos.items():
            won=(i==d['w'])==(sd==0); g=float(won) if sold is None else sold; done.append(dict(slug=s,b=d['b'],cost=sh*c2,pnl=sh*(g-c2),won=won,f=f,c=c2,sd=sd))
    return done
if __name__=='__main__':
    which=sys.argv[1]; print(len(D_),'markets') if which=='a' else None
    if which=='a':
        brief('a look every 2 h',sim(every=24)); brief('every 5 min',sim()); brief('every 5 min, not within 10 min of a new post',sim(quiet=10)); brief('... 20 min',sim(quiet=20))
    if which=='b':
        for w_ in (10,20,30,60): brief(f'every 5 min, cheap for {w_} min already',sim(wait=w_))
    if which=='c':
        brief('cheap for 10 min, no new post for 10',sim(wait=10,quiet=10)); brief('cheap for 20 min, no new post for 20',sim(wait=20,quiet=20)); brief('cheap for 60 min, no new post for 20',sim(wait=60,quiet=20)); brief('cheap for 10, 5c',sim(wait=10,th=.05))
    if which=='d':
        brief('cheap for 10, quiet 10, sold at fair +5c',sim(wait=10,quiet=10,out=.05)); brief('cheap for 10, quiet 10, sold at fair +2c',sim(wait=10,quiet=10,out=.02)); brief('half, 2c, 10, 10',sim(wait=10,quiet=10,w=.5,th=.02)); brief('yes 1c+25%, 10, 10',sim(wait=10,quiet=10,th=.01,rel=.25,side='yes'))

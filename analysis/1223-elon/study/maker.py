"""Orders that rest around the middle of the post-count markets: what do they lose to those who hit them? 17 to 23 December, minute prices and every trade.

An order of 50 shares on each side, `back` x 5.5c from the middle, moved every minute. Hit by trades beyond its price, and (hardest case) whenever the
middle has jumped over it a minute later. Worth of a fill: the middle 30 minutes later. By hours left and by what one more post does to our fair price."""
import sys, pickle, collections
sys.path.insert(0,'/home/user/polymarket-terminal/src')
from seconds import *
from polysim.tweets import Pace, POSTERS, Bucket
N=50.; V=.055
def table():
    X=tape(); Pp=posts(); C=np.array([p[0] for p in Pp]); I=np.array([p[1] for p in Pp]); o=np.argsort(I); out=[]
    paces={}
    for s,x in X.items():
        ms=x['minute']
        if not ms: continue
        names=x['names']; M=[(i,np.array(ms[k],float)) for i,k in enumerate(names) if k in ms and len(ms[k])>200]
        if not M: continue
        t0=min(q[0,0] for _,q in M); t1=min(max(q[-1,0] for _,q in M),x['b']); grid=np.arange(math.ceil(t0/60)*60+60,t1,60.)
        if len(grid)<100: continue
        mid=np.full((len(grid),len(names)),np.nan)
        for i,q in M:
            j=np.searchsorted(q[:,0],grid+1)-1; ok=(j>=0)&(grid-q[np.maximum(j,0),0]<180); mid[ok,i]=q[j[ok],1]
        # our fair price and what one more post changes, every 5 minutes, with the posts the counter had by then
        bk=[Bucket(slug='',condition='',event=s,name=k,lo=lo,hi=None if hi>10**5 else hi,start=x['a'],end=x['b'],yes='',no='',fee_rate=.01,who='elon') for k,(lo,hi) in zip(names,x['bins'])]
        fair=np.full(mid.shape,np.nan); more=np.full(mid.shape,np.nan)
        for g in range(0,len(grid),5):
            now=grid[g]; key=int(now//300)
            if key not in paces: paces[key]=Pace(sorted(C[(I<=now)]),now,POSTERS['elon'])
            p=paces[key]; seen=int(((C>=x['a'])&(C<min(now,x['b']))&(I<=now)).sum())
            f=np.array(p.chances(now,seen,bk)); h=np.array(p.chances(now,seen+1,bk)) if now>x['a'] else f; fair[g:g+5]=f; more[g:g+5]=h-f
        out.append(dict(slug=s,a=x['a'],b=x['b'],names=names,bins=x['bins'],grid=grid,mid=mid,fair=fair,more=more,t=x['t'],k=x['k'],d=x['d'],p=x['p'],z=x['z']))
        print(s[-30:],mid.shape,'minutes with a price',int((~np.isnan(mid)).sum()),flush=True)
    return out
if __name__=='__main__':
    R=table(); pickle.dump(R,open('/tmp/maker.pkl','wb'))

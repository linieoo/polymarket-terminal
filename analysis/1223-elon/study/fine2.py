"""The new variant with a look every 5 minutes (35 markets, October to December, counter as late as it was): does the sale at 5c over our price survive when a single price isn't believed?"""
import sys; sys.argv=['x','z']; from fine import *
def sim2(th=.03,rel=0.,wait=30,quiet=20,out=None,confirm=1,side='both',stake=20.,maxsh=200,buys=1,again=12):
    done=[]
    for s,d in D_.items():
        n=len(d['t']); lots={}; last={}; cnt={}; ok=np.zeros((d['p'].shape[1],2),int); ex=np.zeros((d['p'].shape[1],2),int); low=np.full((d['p'].shape[1],2),9.)
        for j in range(n):
            x=d['m'][j]; sm=np.nansum(x)
            if not .94<=sm<=1.1: ok[:]=0; ex[:]=0; low[:]=9; continue
            q=d['p'][j]; h=hs(np.nan_to_num(x),d['t'][j],d['a']); hold=quiet and d['quiet'][j]<quiet*60
            for sd in (0,1):
                if side=='yes' and sd: continue
                mid=x if sd==0 else 1-x; f=q if sd==0 else 1-q; c=mid+h; c2=c+fee(c); e=f-c2
                good=(e>=np.maximum(th,rel*c2))&(c<.995)&(c>.001)&~np.isnan(x); ok[:,sd]=np.where(good,ok[:,sd]+1,0)
                b=mid-h; b=b-fee(b); dear=(out is not None)&~np.isnan(b)&(b>=f+(out or 0)); ex[:,sd]=np.where(dear,ex[:,sd]+1,0); low[:,sd]=np.where(dear,np.minimum(np.where(ex[:,sd]>confirm,9,low[:,sd]),b),9.)
                if hold: continue
                for i in np.nonzero(dear&(ex[:,sd]>=confirm))[0]:
                    for (sh,cc,t,ff) in lots.pop((i,sd),[]): done.append(dict(slug=s,b=d['b'],cost=sh*cc,pnl=sh*(min(b[i],low[i,sd])-cc),won=None,f=ff,c=cc,sd=sd,held=(d['t'][j]-t)/3600))
                for i in np.nonzero(good&(ok[:,sd]*5>wait))[0]:
                    if cnt.get((i,sd),0)>=buys or d['t'][j]-last.get((i,sd),-1e18)<again*3600: continue
                    sh=min(stake/c2[i],maxsh*stake/20); lots.setdefault((i,sd),[]).append((sh,c2[i],d['t'][j],f[i])); cnt[i,sd]=cnt.get((i,sd),0)+1; last[i,sd]=d['t'][j]
        for (i,sd),L in lots.items():
            for (sh,cc,t,ff) in L: won=(i==d['w'])==(sd==0); done.append(dict(slug=s,b=d['b'],cost=sh*cc,pnl=sh*(won-cc),won=won,f=ff,c=cc,sd=sd,held=(d['b']-t)/3600))
    return done
if __name__=='__main__':
    print(len(D_),'markets')
    brief('t1: 3c, held',sim2()); brief('t3: 3c, sold at +5c',sim2(out=.05)); brief('  the price seen twice, the lower one',sim2(out=.05,confirm=2)); brief('  three times',sim2(out=.05,confirm=3))
    brief('1c+25%, held',sim2(th=.01,rel=.25)); brief('1c+25%, sold at +5c',sim2(th=.01,rel=.25,out=.05)); brief('  the price seen twice, the lower one',sim2(th=.01,rel=.25,out=.05,confirm=2)); brief('  three times',sim2(th=.01,rel=.25,out=.05,confirm=3)); brief('  sold at +0c, seen three times',sim2(th=.01,rel=.25,out=.0,confirm=3)); brief('  sold at +2c, seen three times',sim2(th=.01,rel=.25,out=.02,confirm=3))
    brief('  up to 4 buys of $10',sim2(th=.01,rel=.25,out=.05,confirm=2,buys=4,stake=10.)); brief('t4: only yes, held',sim2(th=.01,rel=.25,side='yes')); brief('  sold at +5c, seen twice',sim2(th=.01,rel=.25,side='yes',out=.05,confirm=2))

"""A second, wilder state in the distribution of the posts to come: does it describe the far ends better? Fitted on the first part, judged on the rest."""
from load import *
import math
from model import Model
from scipy.special import gammaln, logsumexp, betainc
from scipy.optimize import minimize
T=np.array([p[0] for p in posts()]); T0=T[0]; m=Model(T,**dict(elon=dict(a=.168,c=.042),trump=dict(a=.39,c=.071))[WHO]); half=6.
BAD=[(ts('2026-05-11T00:00:00Z'),ts('2026-05-30T00:00:00Z'))] if WHO=='trump' else []
Hs=(6,12,24,48,96,168)
def full(H,step):
    out=[]
    for now in np.arange(T0+60*86400,T[-1]-H*3600,step):
        if any(a<now<b or a<now+H*3600<b for a,b in BAD): continue
        c=m.clock(now); x=c.exposure(now,now+H*3600); out.append([now,x,np.searchsorted(T,now+H*3600)-np.searchsorted(T,now),math.log(m.level(now))])
    return np.array(out)
DD={H:full(H,max(3600,H*900)) for H in Hs}
def nb(y,mu,phi): r=1/phi; return gammaln(r+y)-gammaln(y+1)-gammaln(r)+r*np.log(r/(r+mu))+y*np.log(mu/(r+mu))
def sf(y,mu,phi): r=1/phi; return np.where(y>0,betainc(np.maximum(y,1e-9),r,mu/(r+mu)),1.)   # P(N>=y)
def parts(p,D):
    a,c=np.exp(p[:2]); mu=np.exp(D[:,3]+np.log(D[:,1])+p[2]); one=[(0.,mu,a/D[:,1]+c)]
    if len(p)==3: return one
    w=1/(1+math.exp(-p[3])); g=math.exp(p[4]); k=math.exp(p[5])
    return [(math.log(1-w),mu,a/D[:,1]+c),(math.log(w),mu*g,(a/D[:,1]+c)*k)]
def ll(p,D): return logsumexp([lw+nb(D[:,2],mu,phi) for lw,mu,phi in parts(p,D)],axis=0)
def tail(p,D): return sum(np.exp(lw)*sf(D[:,2],mu,phi) for lw,mu,phi in parts(p,D)), 1-sum(np.exp(lw)*sf(D[:,2]+1,mu,phi) for lw,mu,phi in parts(p,D))
cut=np.quantile(DD[24][:,0],.5)
def fit(lim,x0): return minimize(lambda p:-sum(ll(p,DD[H][DD[H][:,0]<lim-H*3600]).mean() for H in Hs)+.02*sum(np.square(p[2:])),x0,method='Nelder-Mead',options=dict(maxiter=1500,maxfev=1500,xatol=1e-3,fatol=1e-4)).x
if __name__=='__main__':
    print(WHO,'log score on the second half, by hours ahead',Hs)
    for nm,x0 in (('one state',[math.log(.2),math.log(.05),0.]),('two states',[math.log(.15),math.log(.04),-.05,-1.7,.4,.7])):
        a=fit(cut,x0); b=fit(1e12,x0)
        show=lambda p: 'a %.3f c %.3f shift %.3f'%(np.exp(p[0]),np.exp(p[1]),p[2])+('' if len(p)==3 else ' | wild %.2f of the time, mean x%.2f, spread x%.2f'%(1/(1+math.exp(-p[3])),math.exp(p[4]),math.exp(p[5])))
        print(nm.ljust(11),' '.join(f'{ll(a,DD[H][DD[H][:,0]>=cut]).mean():8.3f}' for H in Hs),' first half:',show(a),' all:',show(b))
        for H in (24,48,96,168):
            for pn,p,D in (('second half, fitted before',a,DD[H][DD[H][:,0]>=cut]),('all, fitted on all',b,DD[H])):
                hi,lo=tail(p,D); print(f'   {H:3d} h {pn:27s} above 90/95/98/99/99.5%:',' '.join(f'{np.mean(hi<q)*100:5.1f}' for q in (.1,.05,.02,.01,.005)),'  below 10/5/2/1/.5%:',' '.join(f'{np.mean(lo<q)*100:5.1f}' for q in (.1,.05,.02,.01,.005)))

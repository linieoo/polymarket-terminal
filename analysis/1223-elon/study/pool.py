"""One dispersion rule for all horizons: variance = mean + mean^2 (a/x + c), x = days of exposure left; half-life of his pace. Fitted month by month on the past only."""
from better import *
def full(H,step,hls):
    out=[]
    for now in np.arange(T0+15*86400,T[-1]-H*3600,step):
        c=m.clock(now); x=c.exposure(now,now+H*3600); out.append([now,x,((T>=now)&(T<now+H*3600)).sum()]+[math.log(lev(now,h)) for h in hls])
    return np.array(out)
hls=(2,3,5,7,10,14); Hs=(3,6,12,24,48,96,168); DD={H:full(H,max(3600,H*1200),hls) for H in Hs}
def ll(p,D,j):
    a,c=np.exp(p[:2]); mu=np.exp(D[:,3+j]+np.log(D[:,1])+p[2]); r=1/(a/D[:,1]+c); y=D[:,2]
    return gammaln(r+y)-gammaln(y+1)-gammaln(r)+r*np.log(r/(r+mu))+y*np.log(mu/(r+mu))
ms=[ts(f'2026-{mo:02d}-01T05:00:00Z') for mo in range(2,13)]+[T[-1]]
print('half-life'.ljust(12),' '.join(f'{H:7d}h' for H in Hs),'  a, c at the first and last month')
for j,h in enumerate(hls):
    res={H:[] for H in Hs}; par=[]
    for a,b in zip(ms[:-1],ms[1:]):
        f=lambda p:-sum(ll(p,DD[H][DD[H][:,0]<a-H*3600],j).mean() for H in Hs)+.5*p[2]**2
        p=minimize(f,[math.log(.18),math.log(.03),0.],method='Nelder-Mead',options=dict(maxiter=300)).x; par.append(p)
        for H in Hs: D=DD[H]; res[H].append(ll(p,D[(D[:,0]>=a)&(D[:,0]<b)],j))
    print(f'{h:5d} days  ',' '.join(f'{np.concatenate(res[H]).mean():8.3f}' for H in Hs),'  ',np.exp(par[0][:2]).round(3),par[0][2].round(3),np.exp(par[-1][:2]).round(3),par[-1][2].round(3),flush=True)

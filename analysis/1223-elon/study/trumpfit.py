from better import *
def full(H,step,hls):
    out=[]
    for now in np.arange(T0+15*86400,T[-1]-H*3600,step):
        if ts('2026-05-11T00:00:00Z')<now<ts('2026-05-30T00:00:00Z') or ts('2026-05-11T00:00:00Z')<now+H*3600<ts('2026-05-30T00:00:00Z'): continue   # the counter lost posts then
        c=m.clock(now); x=c.exposure(now,now+H*3600); out.append([now,x,((T>=now)&(T<now+H*3600)).sum()]+[math.log(lev(now,h)) for h in hls])
    return np.array(out)
hls=(3,6,10,14,21,30); Hs=(6,12,24,48,96,168); DD={H:full(H,max(3600,H*1200),hls) for H in Hs}
def ll(p,D,j):
    a,c=np.exp(p[:2]); mu=np.exp(D[:,3+j]+np.log(D[:,1])+p[2]); r=1/(a/D[:,1]+c); y=D[:,2]
    return gammaln(r+y)-gammaln(y+1)-gammaln(r)+r*np.log(r/(r+mu))+y*np.log(mu/(r+mu))
print('half-life'.ljust(12),' '.join(f'{H:7d}h' for H in Hs),' a, c, shift: first half, all')
cut=ts('2026-07-01T00:00:00Z')
for j,h in enumerate(hls):
    par=[]
    for lim in (cut,T[-1]):
        f=lambda p:-sum(ll(p,DD[H][DD[H][:,0]<lim-H*3600],j).mean() for H in Hs)+.5*p[2]**2
        par.append(minimize(f,[math.log(.18),math.log(.03),0.],method='Nelder-Mead',options=dict(maxiter=300)).x)
    print(f'{h:5d} days  ',' '.join(f'{ll(par[0],DD[H][DD[H][:,0]>=cut],j).mean():8.3f}' for H in Hs),'  ',np.exp(par[0][:2]).round(3),par[0][2].round(3),np.exp(par[1][:2]).round(3),par[1][2].round(3),flush=True)

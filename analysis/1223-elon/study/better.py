"""Which memory of his pace foretells the count best, over the whole year (each month foretold from the months before)."""
from load import *; from model import *
from scipy.optimize import minimize
from scipy.special import gammaln
P=posts(); T=np.array([p[0] for p in P]); T0=T[0]
HL=(1,3,7,14,30,60)
def lev(now,h):
    u=T[(T<now)&(T>now-6*h*86400)]; f=max(T0,now-6*h*86400); lam=math.log(2)/(h*86400)
    return (np.exp(-lam*(now-u)).sum()+.5)/((1-math.exp(-lam*(now-f)))/lam/86400+.01)
m=Model(T,a=.21,b=1.,half=14.)
def table(H,step):
    out=[]
    for now in np.arange(T0+15*86400,T[-1]-H*3600,step):
        c=m.clock(now); x=c.exposure(now,now+H*3600); r=[((T<now-a*3600)&(T>=now-b*3600)).sum() for a,b in ((0,1),(1,3),(3,8))]; e=[c.exposure(now-b*3600,now-a*3600) for a,b in ((0,1),(1,3),(3,8))]
        out.append([now,x,((T>=now)&(T<now+H*3600)).sum()]+[math.log(lev(now,h)) for h in HL]+r+e)
    return np.array(out)
def nll(p,D,use,rec):
    w=np.zeros(len(HL)); w[list(use)]=p[:len(use)]; w[use[-1]]+=1-w.sum(); L=D[:,3:3+len(HL)]@w; k=len(use); lm=L+np.log(D[:,1])+p[k]
    if rec:
        L0=np.exp(L); r=D[:,3+len(HL):6+len(HL)]; e=D[:,6+len(HL):9+len(HL)]
        lm=lm+(p[k+2:k+5]*np.log((r+.5)/(L0[:,None]*e+.5))).sum(1)
    mu=np.exp(np.clip(lm,-7,7)); rr=D[:,1]*np.exp(-p[k+1]); y=D[:,2]
    return -(gammaln(rr+y)-gammaln(y+1)-gammaln(rr)+rr*np.log(rr/(rr+mu))+y*np.log(mu/(rr+mu)))
def fit(D,use,rec):
    k=len(use); p0=np.r_[np.full(k,1/k),0,math.log(.21),np.zeros(3 if rec else 0)]
    pen=lambda p:.002*((p[:k]-1/k)**2).sum()+.02*p[k]**2+(.002*(p[k+2:]**2).sum() if rec else 0)
    return minimize(lambda p:nll(p,D,use,rec).mean()+pen(p),p0,method='BFGS',options=dict(maxiter=60)).x
if __name__=='__main__':
    ms=[ts(f'{y}-{mo:02d}-01T05:00:00Z') for y,mo in [(2026,i) for i in range(2,13)]]+[T[-1]]
    models={'14':((3,),0),'7':((2,),0),'30':((4,),0),'1+7+30':((0,2,4),0),'3+14+60':((1,3,5),0),'1+3+7+14+30+60':(tuple(range(6)),0),'3+14+60 & last hours':((1,3,5),1)}
    print(' '*24,'  '.join(f'{k:>20s}' for k in models))
    for H in (3,6,12,24,48,96,168):
        D=table(H,max(3600,H*1200)); res={k:[] for k in models}; ph=[]
        for a,b in zip(ms[:-1],ms[1:]):
            tr=D[D[:,0]<a-H*3600]; te=D[(D[:,0]>=a)&(D[:,0]<b)]
            if len(te)<3: continue
            for k,(u,r) in models.items():
                p=fit(tr,u,r); res[k].append(-nll(p,te,u,r)); 
                if k=='3+14+60': ph.append(math.exp(p[len(u)+1])); last=p
        print(f'{H:4d} h  {len(D):5d}          ','  '.join(f'{np.concatenate(v).mean():20.3f}' for v in res.values()),' dispersion',np.round([ph[0],ph[-1]],2),'last weights',last[:3].round(2),'shift',last[3].round(2),flush=True)

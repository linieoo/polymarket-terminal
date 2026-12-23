"""Are the far ends of our distribution right? At every sixth hour of the past year: chance our model gave to the number that came (from posts alone)."""
import sys, os
sys.path.insert(0,'/home/user/polymarket-terminal/src')
from load import *
from model import Model, nb_cdf_table
import math
A=dict(elon=dict(a=.168,c=.042),trump=dict(a=.39,c=.071))[WHO]
T=np.array([p[0] for p in posts()]); m=Model(T,**A)
print(WHO,len(T),'posts',datetime.fromtimestamp(T[0],NY).date(),datetime.fromtimestamp(T[-1],NY).date())
t0=T[0]+70*86400; t1=T[-1]
for days in (1,2,4,7):
    up=[];n=0
    for now in np.arange(t0,t1-days*86400,6*3600.):
        mu,phi=m.left(now,now+days*86400); k=int(max(60,mu+14*math.sqrt(mu+phi*mu*mu))); cum=np.cumsum(nb_cdf_table(mu,phi,k))
        x=int(np.searchsorted(T,now+days*86400)-np.searchsorted(T,now)); hi=1-(cum[min(x,k)-1] if x>0 else 0.) ; lo=cum[min(x,k)]
        up.append((hi,lo,now))
    U=np.array(up); 
    line=f'{days} days ahead, {len(U)} moments: '
    for q in (.10,.05,.02,.01,.005): line+=f' above the {100-100*q:g}% mark {np.mean(U[:,0]<q)*100:.1f}% ({len(set((U[U[:,0]<q,2]//(days*86400)).astype(int)))} stretches), below {100*q:g}% {np.mean(U[:,1]<q)*100:.1f}%;'
    print(line)

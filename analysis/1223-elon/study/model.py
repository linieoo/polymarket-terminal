"""Chance of every bucket of an Elon post-count market at a moment t, from posts alone.

posts left ~ negative binomial: mean = level x (hours left weighed by his usual clock) x lift from the last hours,
variance = mean + phi x mean^2, phi falling with the exposure left (one burst weighs less in a long window).
Everything is learned from posts before t."""
import math
import numpy as np
from load import NY, datetime
from math import lgamma
HOUR=3600.
class Clock:
    """posts per hour of the NY day, smoothed over neighbours; exposure(a,b) in days"""
    def __init__(s,t,now,days=60,smooth=(.25,.5,.25)):
        u=t[(t<now)&(t>now-days*86400)]
        h=np.array([datetime.fromtimestamp(x,NY).hour for x in u],int) if len(u) else np.zeros(0,int)
        c=np.bincount(h,minlength=24)+1.
        k=np.array(smooth); c=sum(k[j]*np.roll(c,j-1) for j in range(3)); s.w=c/c.sum(); s.now=now
    def exposure(s,a,b):
        if b<=a: return 0.
        x=0.; t=a
        while t<b:
            e=min((math.floor(t/HOUR)+1)*HOUR,b); x+=s.w[datetime.fromtimestamp(t+1,NY).hour]*(e-t)/HOUR; t=e
        return x
def nb_cdf_table(mu,phi,kmax):
    """P(N=k), k=0..kmax for a negative binomial"""
    if mu<=0: p=np.zeros(kmax+1); p[0]=1; return p
    r=1/phi; q=r/(r+mu); k=np.arange(kmax+1)
    lg=np.array([lgamma(r+i)-lgamma(i+1) for i in k])-lgamma(r)
    return np.exp(lg+r*math.log(q)+k*math.log(1-q))
class Model:
    def __init__(s,t,a=.168,b=1.,half=6.,c=.042,recent=.0,rec_h=3.,shift=.03,prior=45.,prior_w=.3):
        s.t=np.asarray(t); s.p=dict(a=a,b=b,c=c,shift=shift,half=half,recent=recent,rec_h=rec_h,prior=prior,prior_w=prior_w); s.clk={}
    def clock(s,now):
        d=int(now//86400)
        if d not in s.clk: s.clk[d]=Clock(s.t,d*86400)
        return s.clk[d]
    def level(s,now):
        """posts a day: exponential weights over the past, each day against its exposure"""
        p=s.p; u=s.t[(s.t<now)&(s.t>now-8*p['half']*86400)]; first=max(s.t[0],now-8*p['half']*86400)
        lam=math.log(2)/(p['half']*86400); num=np.exp(-lam*(now-u)).sum(); den=(1-math.exp(-lam*(now-first)))/lam/86400
        return (num+p['prior']*p['prior_w'])/(den+p['prior_w'])
    def left(s,now,end):
        """(mean, phi) of the posts from now to end"""
        p=s.p; c=s.clock(now); x=c.exposure(now,end); L=s.level(now); mu=L*x*math.exp(p['shift'])
        if p['recent']:
            r=((s.t<now)&(s.t>=now-p['rec_h']*HOUR)).sum(); e=L*c.exposure(now-p['rec_h']*HOUR,now)
            mu=mu+L*p['recent']*((r-e)/L)*min(1,x/.05)
        x=max(x,1e-4); return max(mu,1e-6),p['a']/x**p['b']+p['c']
    def buckets(s,now,start,end,bins,seen=None):
        n=int(((s.t>=start)&(s.t<min(now,end))).sum()) if seen is None else seen
        mu,phi=s.left(max(now,start),end) if now<end else (0,1)
        if now<start:                                    # not started: level is known now, counts from start on
            c=s.clock(now); x=c.exposure(start,end); mu=s.level(now)*x*math.exp(s.p['shift']); phi=s.p['a']/x**s.p['b']+s.p['c']
        k=int(max(60,mu+12*math.sqrt(mu+phi*mu*mu))); pk=nb_cdf_table(mu,phi,k); cum=np.concatenate([[0],np.cumsum(pk)])
        out=[]
        for lo,hi in bins:
            l=min(max(lo-n,0),k+1); h=min(max(hi-n+1,0),k+1); out.append(cum[h]-cum[l] if hi<10**6 else 1-cum[l])
        out=np.array(out); return out/max(out.sum(),1e-12),n,mu,phi

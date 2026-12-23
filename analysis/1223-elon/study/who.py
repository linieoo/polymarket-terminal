"""Who trades in the first seconds after a post, and what does each of them earn?"""
from early import *
import collections
W=collections.defaultdict(lambda:[0,0.,0.,set(),[]]); tot=0
for s,x in X.items():
    f=later(s,x)
    if f is None: continue
    for c in S[(prev>120)&(S>=x['a'])&(S<x['b']-900)]:
        i,j=np.searchsorted(x['t'],[c,c+5])
        for h in range(i,j):
            d,p,k=x['d'][h],x['p'][h],x['k'][h]; m=f(k,c+600)
            if np.isnan(m) or not .02<p<.98: continue
            g=d*(m-p)-fee(p); w=W[x['w'][h]]; w[0]+=1; w[1]+=g*x['z'][h]; w[2]+=x['z'][h]*(p if d>0 else 1-p); w[3].add(c); w[4].append(x['t'][h]-c); tot+=1
print(tot,'trades in 0-5 s by',len(W),'wallets; posts',len({c for w in W.values() for c in w[3]}))
for k,w in sorted(W.items(),key=lambda z:-z[1][0])[:14]: print(k,w[0],'trades after',len(w[3]),'posts, earned $',round(w[1]),'on $',round(w[2]),'median second',np.median(w[4]))
print('best:'); 
for k,w in sorted(W.items(),key=lambda z:-z[1][1])[:8]: print(k,w[0],'trades after',len(w[3]),'posts, earned $',round(w[1]),'on $',round(w[2]),'median second',np.median(w[4]))

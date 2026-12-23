"""What did real takers earn who traded N seconds after a post: against the middle ten minutes later, and against the result; fee included."""
from seconds import *
from live import Q
X=tape(); S=np.sort(T); prev=np.r_[1e9,np.diff(S)]
def later(s,x):
    """function (bucket, time) -> middle price"""
    g=grid(s) if s in E else None
    if g: 
        return lambda k,t: (lambda xy: (lambda i: xy[1][i] if i>=0 and xy[0][i]>t-1500 else np.nan)(np.searchsorted(xy[0],t,'right')-1))(g[x['names'][k]]) if x['names'][k] in g else np.nan
    if s in Q:
        q={k:(np.array([r[0] for r in v]),np.array([((r[1] or 0)+(r[2] or 1))/2 if not r[3] else np.nan for r in v])) for k,v in Q[s].items()}
        def f(k,t):
            n=x['names'][k]
            if n not in q: return np.nan
            i=np.searchsorted(q[n][0],t+120,'right')-1; return q[n][1][i] if i>=0 else np.nan
        return f
def table(quiet,edges,wait=600,sel=None):
    acc={}
    for s,x in X.items():
        f=later(s,x)
        if f is None: continue
        n=int(((T>=x['a'])&(T<x['b'])).sum()); win=next((i for i,(lo,hi) in enumerate(x['bins']) if lo<=n<=hi),None) if x['closed'] and x['b']<ts('2026-12-17T00:00:00Z') else None
        for c in S[(prev>quiet)&(S>=x['a'])&(S<x['b']-900)]:
            i,j=np.searchsorted(x['t'],[c+edges[0],c+edges[-1]])
            for h in range(i,j):
                d,p,k=x['d'][h],x['p'][h],x['k'][h]; m=f(k,c+wait)
                if np.isnan(m) or not .02<p<.98: continue
                b=np.searchsorted(edges,x['t'][h]-c,'right')-1; g=d*(m-p)-fee(p); e=d*((k==win)-p)-fee(p) if win is not None else np.nan
                acc.setdefault(b,[]).append((g,x['z'][h]*(p if d>0 else 1-p),c,e,x['z'][h]))
    print(f'after {quiet//60} quiet minutes, middle {wait//60} min after the post'); 
    for b in sorted(acc):
        r=np.array(acc[b]); cl={}
        for g,_,c,_,_ in acc[b]: cl.setdefault(c,[]).append(g)
        v=np.array([np.mean(z) for z in cl.values()]); w=r[:,1]; gg=np.clip(r[:,4],0,2000)
        print(f'  {edges[b]:>5d}..{edges[b+1]:<5d}s {len(r):6d} trades after {len(cl):4d} posts  {np.mean(r[:,0])*100:6.2f}c a share (by post {v.mean()*100:6.2f} +-{v.std(ddof=1)/math.sqrt(len(v))*100:.2f})  by money {np.average(r[:,0],weights=w)*100:6.2f}c  total won ${(r[:,0]*r[:,4]).sum():8.0f}  to the end {np.nanmean(r[:,3])*100:6.2f}c')
if __name__=='__main__':
    e1=np.array([-120,-30,0,1,2,3,4,5,7,10,15,20,30,45,60,120,300]); table(1800,e1); table(300,e1); table(0,np.array([0,2,5,10,30,60,120]))

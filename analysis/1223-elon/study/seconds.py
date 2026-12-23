"""Second by second: how soon do traders act after a post, and what do those earn who are early?"""
from versus import *
TD='/home/user/audit/d/elon-tape/tape/'
def tape():
    out={}
    for f in sorted(glob.glob(TD+'*.json.gz')):
        r=json.load(gzip.open(f,'rt')); s=r['slug']; bins=sorted((rng(k),k) for k in r['buckets'] if rng(k)); rows=[]
        for i,(_,k) in enumerate(bins):
            for t,yes,buy,p,z,w in r['buckets'][k]['trades']:
                # as a price of Yes and a direction: +1 somebody pays up for Yes, -1 somebody sells Yes or pays up for No
                rows.append((t,i,(1 if buy else -1)*(1 if yes else -1),p if yes else 1-p,z,w))
        rows.sort(); a,b=slug_window(s,ts(r['endDate'])); out[s]=dict(bins=[x for x,_ in bins],names=[k for _,k in bins],a=a,b=b,t=np.array([x[0] for x in rows]),k=np.array([x[1] for x in rows]),d=np.array([x[2] for x in rows]),p=np.array([x[3] for x in rows]),z=np.array([x[4] for x in rows]),w=[x[5] for x in rows],closed=r['closed'],minute={k:v['minute'].get('points') for k,v in r['buckets'].items() if v['minute'].get('points')})
    return out
if __name__=='__main__':
    X=tape(); S=np.sort(T); prev=np.r_[1e9,np.diff(S)]
    print(len(X),'markets',sum(len(x['t']) for x in X.values()),'trades'); 
    edges=np.array([-300,-120,-60,-30,-15,-10,-5,0,5,10,15,20,30,45,60,90,120,150,180,240,300,420,600,900])
    for nm,q in (('first post after 30 quiet minutes',1800),('after 10 quiet minutes',600)):
        h=np.zeros(len(edges)-1); v=np.zeros(len(edges)-1); n=0
        for x in X.values():
            for c in S[(prev>q)&(S>=x['a'])&(S<x['b'])]:
                i,j=np.searchsorted(x['t'],[c-300,c+900]); 
                if j-i<1: continue
                n+=1; hh,_=np.histogram(x['t'][i:j]-c,edges); vv,_=np.histogram(x['t'][i:j]-c,edges,weights=x['p'][i:j]*x['z'][i:j]); h+=hh; v+=vv
        w=np.diff(edges); print(nm,n,'post x market'); print('  seconds  ',' '.join(f'{a:>6d}' for a in edges[:-1])); print('  trades/min',' '.join(f'{a:6.2f}' for a in h/w*60/n)); print('  $/min     ',' '.join(f'{a:6.0f}' for a in v/w*60/n))

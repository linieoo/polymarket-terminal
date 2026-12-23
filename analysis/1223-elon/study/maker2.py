import pickle, sys, collections, numpy as np
R=pickle.load(open('/tmp/maker.pkl','rb')); N=50.; V=.055
def sim(back,guard=None,every=1):
    """rows: hours left, middle, |change of our price by one more post|, fair - middle, pool part, loss by trades, loss by jumps, shares, fills"""
    out=[]
    for r in R:
        mid,g0=r['mid'],r['grid'][0]; T,K=mid.shape; q=mid[(np.arange(T)//every)*every]
        gone=np.isnan(q); d=back*V; bid=np.where(gone,-9,np.floor((q-d)*1000+1e-6)/1000); ask=np.where(gone,9,np.ceil((q+d)*1000-1e-6)/1000)
        left=[np.full((T,K),N),np.full((T,K),N)]; last=mid.copy()
        for i in range(1,T): last[i]=np.where(np.isnan(last[i]),last[i-1],last[i])
        win=(last[-1]>.5).astype(float) if r['b']<=r['grid'][-1]+120 else last[-1]
        later=np.vstack([last[30:],np.tile(win,(30,1))]); L=np.zeros((T,K)); J=np.zeros((T,K)); S=np.zeros((T,K)); F=np.zeros((T,K))
        ok=lambda side,g,k: True
        fair=r['fair']; allow=[np.ones((T,K),bool)]*2
        if guard is not None: allow=[~np.isnan(fair)&(fair-bid>=guard),~np.isnan(fair)&(ask-fair>=guard)]
        gi=((r['t']-1-g0)//60).astype(int); ok=(gi>=0)&(gi<T)
        for g,k,dd,p,z in zip(gi[ok],r['k'][ok],r['d'][ok],r['p'][ok],r['z'][ok]):
            s=0 if dd<0 else 1; o=bid[g,k] if s==0 else ask[g,k]
            if o<=0 or o>=1 or not allow[s][g,k] or (p-o if s else o-p)<=1e-6: continue
            n=min(z,left[s][g,k]); 
            if n<=0: continue
            left[s][g,k]-=n; L[g,k]+=n*((o-later[g,k]) if s==0 else (later[g,k]-o)); S[g,k]+=n; F[g,k]+=1
        nxt=np.vstack([mid[1:],mid[-1:]])
        with np.errstate(invalid='ignore'):
            for s,hit in ((0,nxt<=bid-.005),(1,nxt>=ask+.005)):
                hit=hit&~gone&allow[s]; n=np.where(hit,left[s],0); J+=n*((bid-later) if s==0 else (later-ask)); 
        m=np.where(np.isnan(q),0,q); w=np.where((m>=.05)&(m<=.95),np.minimum(m,1-m)**1.6,0); w=w/np.maximum(w.sum(1,keepdims=True),1e-9)*100
        h=(r['b']-r['grid'])/3600; started=r['grid']>=r['a']
        out.append(dict(h=np.repeat(h[:,None],K,1),m=q,more=np.abs(r['more']),gap=fair-q,pool=w,L=L,J=J,S=S,F=F,both=(allow[0]&allow[1]),one=(allow[0]|allow[1]),slug=r['slug'],started=np.repeat(started[:,None],K,1)))
    return out
def show(o,cond,nm):
    a={k:[] for k in ('L','J','S','F','pool')}; n=0
    for x in o:
        with np.errstate(invalid='ignore'): j=cond(x)&(x['m']>=.1)&(x['m']<=.9)
        n+=j.sum(); [a[k].append(x[k][j]) for k in a]
    a={k:np.concatenate(v) for k,v in a.items()}; dd=max(n/1440,1e-9)
    print(f"  {nm:26s} {dd:6.1f} bucket-days, pool {a['pool'].mean() if n else 0:5.1f}$ | hits a day {a['F'].sum()/dd:5.1f}, shares {a['S'].sum()/dd:6.0f}, lost to trades {a['L'].sum()/dd:7.2f}$, to jumps {a['J'].sum()/dd:7.2f}$ a day; a share {a['L'].sum()/max(a['S'].sum(),1)*100:5.2f}c")
if __name__=='__main__':
    for back in (.2,.4,.7):
        o=sim(back); print('back',back,'every minute, 50 shares a side, middle 10 to 90c')
        for a,b in ((0,3),(3,6),(6,12),(12,24),(24,48),(48,96),(96,168),(168,400)): show(o,lambda x:(x['h']>=a)&(x['h']<b),f'{a} to {b} h left')
        for a,b in ((0,.002),(.002,.004),(.004,.007),(.007,.012),(.012,.02),(.02,1)): show(o,lambda x:(x['more']>=a)&(x['more']<b)&x['started'],f'one post moves {a*100:.1f}-{b*100:.1f}c')

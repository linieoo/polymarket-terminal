"""The same purchases on the real books of the last days (best bid and ask every minute since 17 Dec), nothing tuned on them."""
import sys; from versus import *; from trade import say
def books():
    ev={}; q={}
    for l in gzip.open(D+'books.jsonl.gz','rt'):
        r=json.loads(l)
        if 'event' in r: 
            e=r['event']; s=e['slug']; ev[s]=e; continue
        s=r.get('slug')
        for k,v in (r.get('b') or {}).items(): q.setdefault(s,{}).setdefault(k,[]).append((r['ts']/1000,v[0],v[1],v[3],v[4]))
    return ev,q
EV,Q=books()
def counters():
    """(start,end) -> times and totals of the official counter as we saw it"""
    tr={t['id']:t for t in json.load(gzip.open(D+'trackings.json.gz','rt'))}; ser={}
    for l in gzip.open(D+'counter.jsonl.gz','rt'):
        r=json.loads(l)
        if 'new' in r: tr.setdefault(r['new']['id'],r['new'])
        else: ser.setdefault(r['id'],[]).append((r['ts']/1000,r['s']['total']))
    out={}
    for k,v in ser.items():
        t=tr.get(k)
        if t and 'weet' in t['title']: out[(round(ts(t['startDate'])/3600),round(ts(t['endDate'])/3600))]=(np.array([a for a,_ in v]),np.array([b for _,b in v]))
    return out
CNT=counters()
def live_rows(model,step=600,lag=None,end=None):
    seen=I if lag is None else T+lag; out=[]
    for s,q in Q.items():
        a,b=window(EV[s]) if s in EV else slug_window(s) if s else (None,None)
        if a is None: continue
        bins=sorted((rng(k),k) for k in q if rng(k)); names=[k for _,k in bins]; bb=[r for r,_ in bins]
        t0=max(min(v[0][0] for v in q.values()),a-3*86400); t1=min(b,max(v[-1][0] for v in q.values()))
        ct=CNT.get((round(a/3600),round(b/3600))); n=int(ct[1][-1]) if ct else int(((T>=a)&(T<b)).sum()); closed=b<T[-1]-600 or (end and b<end)
        w=next((i for i,(lo,hi) in enumerate(bb) if lo<=n<=hi),None) if closed else None
        off=[k for i,k in enumerate(names) if q[k][-1][4] and json.loads(q[k][-1][4] if isinstance(q[k][-1][4],str) else json.dumps(q[k][-1][4]))[0] in ('1',1,'1.0')]
        idx={k:np.array([x[0] for x in q[k]]) for k in names}
        for now in np.arange(t0+60,t1-600,step):
            bid=[];ask=[]
            for k in names:
                i=np.searchsorted(idx[k],now,'right')-1; r=q[k][i] if i>=0 else None
                bid.append((r[1] or 0.) if r and not r[3] else np.nan); ask.append((r[2] or 1.) if r and not r[3] else np.nan)
            c=int(((T>=a)&(T<b)&(seen<=now)).sum())
            if ct and lag is None: j=np.searchsorted(ct[0],now,'right')-1; c=int(ct[1][j]) if j>=0 else c
            p,_,mu,phi=model.buckets(now,a,b,bb,seen=c)
            bid=np.array(bid,float); ask=np.array(ask,float)
            out.append(dict(slug=s,a=a,b=b,now=now,left=(b-now)/3600,p=p,bid=bid,ask=ask,m=np.nan_to_num((bid+ask)/2,nan=.0005),w=w,bins=bb,n=c,mu=mu,days=(b-a)/86400,off=off,names=names))
    return out
def live_buys(R,th,rel=0.,left=(1,400),w=1.,side='both',stake=20.):
    done=set(); out=[]
    for x in R:
        if not left[0]<=x['left']<left[1]: continue
        m=x['m']; q=w*x['p']+(1-w)*m/m.sum()
        for i in range(len(m)):
            if np.isnan(x['ask'][i]): continue
            for sd in ('yes','no'):
                if side!='both' and side!=sd: continue
                c=x['ask'][i] if sd=='yes' else 1-x['bid'][i]; f=q[i] if sd=='yes' else 1-q[i]
                if c>=.995 or c<=.0005: continue
                c2=c+fee(c)
                if f-c2<max(th,rel*c2) or (x['slug'],i,sd) in done: continue
                done.add((x['slug'],i,sd)); sh=stake/c2
                won=None if x['w'] is None else (i==x['w'])==(sd=='yes')
                out.append(dict(slug=x['slug'],b=x['b'],left=x['left'],c=c2,f=f,sd=sd,won=won,sh=sh,edge=f-c2,days=x['days'],name=x['names'][i],now=x['now'],pnl=None if won is None else sh*(won-c2),n=x['n']))
    return out
if __name__=='__main__':
    m=Model(T); R=live_rows(m)
    for s in dict.fromkeys(x['slug'] for x in R):
        x=[y for y in R if y['slug']==s]; l=x[-1]; print(s[20:],'steps',len(x),'posts',l['n'],'won by count',l['names'][l['w']] if l['w'] is not None else None,'official',l['off'],'hours seen',round(x[0]['left']),'->',round(l['left'],1))
    C=[x for x in R if x['w'] is not None]; print('log score, markets that have ended'); logs(C)
    for th in (.01,.02,.03,.05): say(f'edge {th*100:.0f}c',[b for b in live_buys(R,th) if b['won'] is not None])
    say('edge 3c only no',[b for b in live_buys(R,.03,side='no') if b['won'] is not None]); say('edge 3c only yes',[b for b in live_buys(R,.03,side='yes') if b['won'] is not None])
    say('weight .75 edge 3c',[b for b in live_buys(R,.03,w=.75) if b['won'] is not None]); say('weight .5 edge 2c',[b for b in live_buys(R,.02,w=.5) if b['won'] is not None])

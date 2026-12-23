"""The real bot program on the recorded week 17-23 December: Gamma, counter and books played back (best prices only, 500 shares each)."""
import sys,time,tempfile,json; sys.path[:0]=['/home/user/polymarket-terminal/src']
from pathlib import Path
from live import *; import polysim.tweets as W
STEP=float(sys.argv[1]) if len(sys.argv)>1 else 240.
seenat=sorted((p[1],p[0]) for p in P); iso=lambda t: datetime.fromtimestamp(t,timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
class Play:
    def __init__(s,now):
        s.now=now; s.tok={}; s.ev={}; s.idx={}
        for slug,q in Q.items():
            if not slug: continue
            w=W.window(slug); ms=[]
            for n,(k,v) in enumerate(q.items()):
                y,no=f'{slug}|{k}|y',f'{slug}|{k}|n'; s.idx[slug,k]=np.array([r[0] for r in v]); ms.append(dict(slug=f'{slug}-{k}',conditionId=f'{slug}{k}',groupItemTitle=k,clobTokenIds=json.dumps([y,no]),outcomes='["Yes","No"]',feesEnabled=True,feeSchedule=dict(rate=.01)))
            s.ev[slug]=dict(slug=slug,endDate=iso(w[1]),markets=ms,first=min(v[0][0] for v in q.values()))
    def at(s,slug,k):
        i=np.searchsorted(s.idx[slug,k],s.now,'right')-1; return Q[slug][k][i] if i>=0 else None
    def get(s,url,body=None):
        if url.endswith('/books'):
            out=[]
            for b in body:
                slug,k,sd=b['token_id'].split('|'); r=s.at(slug,k); bid,ask=(r[1],r[2]) if r and not r[3] else (None,None)
                if sd=='n': bid,ask=(None if ask is None else 1-ask),(None if bid is None else 1-bid)
                L=lambda x:[] if not x or x>=1 else [dict(price=str(round(x,4)),size='500')]
                out.append(dict(asset_id=b['token_id'],bids=L(bid),asks=L(ask)))
            return out
        if 'gamma' in url:
            return [dict(e,markets=[dict(m,closed=bool((r:=s.at(k,m['groupItemTitle'])) and r[3])) for m in e['markets']]) for k,e in s.ev.items() if e['first']<=s.now]
        if '/posts' in url:
            since=ts(url.split('startDate=')[1]+'T00:00:00Z'); n=bisect.bisect_right(seenat,(s.now,1e12)); return dict(data=[dict(platformId=str(c),createdAt=iso(c),importedAt=iso(i)) for i,c in seenat[max(0,n-(400 if s.now-since<4*86400 else 10**6)):n] if c>=since])
        return dict(data=dict(lastSync=iso(s.now)))
    def results(s,due):
        out={}
        for t in due:
            slug,k,sd=t.split('|'); w=W.window(slug); r=rng(k); c=CNT.get((round(w[0]/3600),round(w[1]/3600))); n=int(((T>=w[0])&(T<w[1])).sum())
            if s.now>w[1]+3600: out[t]=['c',(r[0]<=n<=r[1])==(sd=='y'),0]
            elif int(((T>=w[0])&(T<s.now)).sum())>r[1]: out[t]=['c',sd=='n',0]
        return out
w=Play(ts('2026-12-17T16:40:00Z')); out=Path(tempfile.mkdtemp()); args=open('/home/user/polymarket-terminal/deploy/vps/tweets.env.example').read().split('TWEETS_ARGS=')[1].split()
kw={b:{} for a,b in zip(args,args[1:]) if a=='--bot'}
for a,b in zip(args,args[1:]):
    if a=='--param': h,v=b.split('='); i,k=h.split('.'); kw[i][k]=v
kw={k:v for k,v in kw.items() if v.get('who')!='trump'}
paper=W.TweetPaper(out,[W.TweetBot.make(k,**v) for k,v in kw.items()],get=w.get,results=w.results,clock=lambda:w.now,sleep=lambda s:None); t0=time.time(); n=0
while w.now<ts('2026-12-23T20:30:00Z') and time.time()-t0<100: paper.look(); w.now+=STEP; n+=1
print(n,'looks',round((time.time()-t0)/n*1000,1),'ms each, to',datetime.fromtimestamp(w.now,NY)); rows_=[json.loads(l) for l in open(out/'telemetry.jsonl')]
import collections; print(collections.Counter(r['type'] for r in rows_)); print('telemetry kB',(out/'telemetry.jsonl').stat().st_size//1000,out)
for k,b in paper.bots.items():
    S=[r for r in rows_ if r.get('bot_id')==k and r['type']=='settlement']; F=[r for r in rows_ if r.get('bot_id')==k and r['type']=='fill']; ov=[r for r in rows_ if r.get('bot_id')==k and r['type']=='open_value'][-1]
    print(k,len(F),'fills',len(S),'settled',round(sum(float(r['payout'])-r['cost'] for r in S),1),'$ settled; open',len(b.held),'cost',ov['cost'],'worth',ov['value'],'cash',round(b.cash,1),'| edge',round(np.mean([r['edge'] for r in F if r['side']=='BUY']),3),'cheap for min',np.median([r['cheap_min'] for r in F if r['side']=='BUY']).round())

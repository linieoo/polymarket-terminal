import gzip, json, datetime, collections, sys
from zoneinfo import ZoneInfo
F=sys.argv[1] if len(sys.argv)>1 else '/home/user/audit/d/tweets-first/telemetry.jsonl.gz'
R=[json.loads(l) for l in gzip.open(F,'rt')]
hm=lambda t: datetime.datetime.fromtimestamp(t/1000,ZoneInfo('America/New_York')).strftime('%H:%M:%S')
marks=[r for r in R if r['type']=='marks']
bad=0; tot=collections.Counter(); seen=collections.Counter()
P={'t1':(.03,1,20),'t2':(.02,.5,20),'t3':(.03,1,20),'t4':(.01,1,20),'t5':(.03,1,10),'t6':(.03,1,20),'t7':(.03,1,20)}
for r in R:
    if r['type']!='fill': continue
    i=r['market_info']; yes=r['asset']==i['yes']; p=r['price_u']/1e6; n=r['size_u']/1e6; usd=p*n+float(r['fee'])
    m=min(marks,key=lambda m:abs(m['ts']-r['ts'])); seen_n,rows=m['markets'][i['event']]; row=next(x for x in rows if x[0]==i['name'])
    ours=row[1] if yes else 1-row[1]; mk=row[3] if yes else (1-row[2] if row[2] else None)
    edge,w,most=P[r['bot_id']]
    fee=.01*p*(1-p); need=max(edge,(.25*p if r['bot_id']=='t4' else 0)); gap=r['fair']-p-fee
    ok=(r['side']=='SELL') or (gap>=need-1e-6 and usd<=most+.02 and n<=200.001)
    bad+=not ok; tot[r['bot_id']]+=usd; seen[r['bot_id']]+=1
    print(hm(r['ts']),r['bot_id'],r['side'],f"{i['event'][-26:]:26s} {i['name']:>8s} {'Yes' if yes else 'No ':3s} price {p:.3f} x {n:6.1f} = ${usd:5.2f}  limit {r['limit']:.3f} fair {r['fair']:.3f} (marks: ours {ours:.3f}, market's {mk}) margin {gap:.3f} need {need:.3f} cheap {r['cheap_min']:.0f} min offered ${r['offered_usd']:.0f}", '' if ok else '  <-- CHECK')
print('odd:',bad, dict(tot), dict(seen))
o=[r for r in R if r['type']=='open_value'][-7:]
for r in o: print(r['bot_id'],'cost',r['cost'],'value at bids',r['value'],'cash',r['cash'])

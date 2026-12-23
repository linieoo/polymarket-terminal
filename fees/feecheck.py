import json,gzip,urllib.request,time,os
H={'User-Agent':'polysim-research','Accept-Encoding':'gzip'}
def get(u,body=None):
  rq=urllib.request.Request(u,data=body,headers=dict(H,**({'Content-Type':'application/json'} if body else {})))
  r=urllib.request.urlopen(rq,timeout=30); b=r.read()
  if r.headers.get('Content-Encoding')=='gzip': b=gzip.decompress(b)
  return json.loads(b)
# v8w strikes
seen={}
for l in open('/root/polymarket-terminal/data/paper-slow/telemetry.jsonl'):
  if '"v8w"' not in l or '"fill"' not in l: continue
  r=json.loads(l)
  if r.get('type')=='fill' and r.get('bot_id')=='v8w' and r.get('liquidity')=='taker':
    seen.pop(r['slug'],None); seen[r['slug']]=r['market_info']['condition']
mk=[(s,c,'v8w') for s,c in list(seen.items())[-12:]]
# last ended BTC up/down 5m,15m,1h
now=int(time.time())
for slug in (f"btc-updown-5m-{now//300*300-300}", f"btc-updown-15m-{now//900*900-900}"):
  m=get('https://gamma-api.polymarket.com/markets?slug='+slug); mk.append((slug,m[0]['conditionId'],'btc'))
import datetime
et=datetime.datetime.utcfromtimestamp(now//3600*3600-3600-5*3600)
h=et.hour%12 or 12; ap='am' if et.hour<12 else 'pm'
for slug in (f"bitcoin-up-or-down-{et:%B}-{et.day}-{et.year}-{h}{ap}-et".lower(), f"bitcoin-up-or-down-{et:%B}-{et.day}-{h}{ap}-et".lower()):
  m=get('https://gamma-api.polymarket.com/markets?slug='+slug)
  print('hourly try',slug,len(m))
  if m: mk.append((slug,m[0]['conditionId'],'btc')); break
out=gzip.open('/root/morning1223/raw.jsonl.gz','wt'); big=[]
for slug,c,who in mk:
  g=get(f'https://gamma-api.polymarket.com/markets?condition_ids={c}&closed=true') or get(f'https://gamma-api.polymarket.com/markets?condition_ids={c}')
  t=get(f'https://data-api.polymarket.com/v2/trades?condition={c}&limit=100')
  out.write(json.dumps({'slug':slug,'kind':'gamma','data':g})+'\n'); out.write(json.dumps({'slug':slug,'kind':'trades','data':t})+'\n')
  gm=g[0] if g else {}
  print(slug, {k:gm.get(k) for k in gm if 'fee' in k.lower() or k in('makerBaseFee','takerBaseFee')})
  tl=t if isinstance(t,list) else t.get('data',[])
  if who=='v8w':
    for x in tl: big.append((float(x.get('size',0))*float(x.get('price',0)),slug,x))
out.close()
big.sort(key=lambda z:-z[0]); rec=gzip.open('/root/morning1223/receipts.jsonl.gz','wt'); used=set()
for usd,slug,x in big:
  h=x.get('transaction_hash') or x.get('transactionHash'); 
  if not h or h in used: continue
  for rpc in ('https://polygon-bor-rpc.publicnode.com','https://polygon.drpc.org','https://polygon-rpc.com'):
    try:
      r=get(rpc,json.dumps({'jsonrpc':'2.0','id':1,'method':'eth_getTransactionReceipt','params':[h]}).encode())
      if r.get('result'): break
    except Exception as e: r={'error':str(e)}
  rec.write(json.dumps({'slug':slug,'usd':usd,'trade':x,'rpc':rpc,'receipt':r})+'\n'); used.add(h)
  print('receipt',slug,round(usd),'ok' if r.get('result') else r.get('error'))
  if len(used)==5: break
rec.close()

"""Do open orders bind money across markets?  The 11 old New York temperature markets pay a pool of about $650 a day; the wallets that hardly trade are known with their cash and last night's pay."""
import sys, json

import gzrows, numpy as np
D = sys.argv[1].rstrip("/") + "/"  # output of pastfarm.py
tot=0; money=0; score=lambda p,m,v:max(0,(v-abs(p-m))/v)**2
S=[]
for r in gzrows.rows(D+'markets.jsonl.gz'):
    if 'highest temperature in New York City' in r['q'] and r['end'] and r['end']<1797964920-86400*20 or 'be unavailable on November' in r['q']:
        j=lambda x: json.loads(x) if isinstance(x,str) else x
        b,a=[(p,s) for p,s in j(r['bids']) if s>=r['min']],[(p,s) for p,s in j(r['asks']) if s>=r['min']]
        m=(b[0][0]+a[0][0])/2; v=r['v']
        need=sum(p*s for p,s in b if abs(p-m)<v)+sum((1-p)*s for p,s in a if abs(p-m)<v)
        q=(sum(score(p,m,v)*s for p,s in b)+sum(score(p,m,v)*s for p,s in a))/2
        tot+=r['rate']; money+=need
        s1=score(b[0][0],m,v)
        S.append((r['rate'],q,s1)); print(f"{r['q'][40:75]:36s} pool {r['rate']:5.0f}  money needed for the orders that count ${need:9,.0f}  one share at the best price gets {100*r['rate']*s1/q:.4f} cents a day")
print(f"pools together ${tot:.0f} a day, money needed if every order is backed on its own ${money:,.0f}; if one balance backs all markets ${max(money/len(S),0):,.0f} on average")
per=sum(x*s/q for x,q,s in S)   # dollars a day for one share at the best price in all markets
W={'0x24238065':(39095.9,282.12),'0x0f78a0eb':(25223.3,114.98),'0x79534a46':(10016.0,79.52),'0x4370f3db':(10226.2,48.66),'0x7335fb98':(35325.8,43.70),'0x7704569e':(5000.4,38.86),'0x466af058':(2267.8,19.90),'0x625f8a6b':(2569.9,14.72),'0x97397c1e':(2222.9,14.02),'0x8bac1870':(4709.4,9.30)}
print('sum of their pay',round(sum(p for _,p in W.values()),1),' sum of their cash',round(sum(c for c,_ in W.values())))
print(f"one share a side in all 11 markets: {100*per:.3f} cents a day")
for w,(cash,pay) in W.items():
    n=pay/per; print(f"  {w} cash ${cash:9,.0f}, paid ${pay:6.2f}: needs {n:8,.0f} shares a side in each market = ${n*0.98:8,.0f} in one market ({n*.98/cash:4.0%} of its cash), ${n*.98*len(S):10,.0f} in all ({n*.98*len(S)/cash:5.1f} x its cash)")

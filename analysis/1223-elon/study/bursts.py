from load import *
T=np.array([p[0] for p in posts()]); import collections
d=collections.Counter(datetime.fromtimestamp(t,NY).date() for t in T); days=sorted(d); full=[datetime.fromtimestamp(T[0]+i*86400,NY).date() for i in range(int((T[-1]-T[0])/86400)+1)]
x=np.array([d.get(k,0) for k in full]); print(WHO,'a day: mean',x.mean().round(1),'median',np.median(x),'90%',np.percentile(x,90),'99%',np.percentile(x,99),'top',sorted(x)[-12:])
print('days without a post', [(str(k)) for k in full if d.get(k,0)==0][:40])
mo=collections.defaultdict(list)
for k,v in zip(full,x): mo[(k.year,k.month)].append(v)
for k,v in mo.items(): print(k,'mean',np.mean(v).round(1),'max',max(v),'days over 3x the mean',sum(np.array(v)>3*np.mean(v)))
top=sorted(((v,str(k)) for k,v in zip(full,x)),reverse=True)[:14]; print(top)

import sys; from rules import *
import rules
g=sys.argv[1]
if g=='spread':
    R=pickle.load(open(F,'rb'))
    for k in (1.5,2.,3.):
        rules.HS={a:tuple(k*x for x in v) for a,v in HS.items()}; brief(f'spread x{k}',run(R)); brief(f'spread x{k}, sold at fair +5c',run(R,out=.05))
if g=='official':
    R=rows(m,first=14*86400,pre=60); pickle.dump(R,open('/tmp/elonrows3.pkl','wb')); brief('official counter as it was',run(R))
    tv=lambda x: .5*np.abs(x['p']-x['m']/x['m'].sum()).sum()
    v=np.array([tv(x) for x in R]); print('distance model/market 50/90/99 %',np.percentile(v,[50,90,99]).round(2))
    for lim in (.3,.4,.5,.6): brief(f'official, only while model and market are within {lim}',run([x for x in R if tv(x)<=lim]))
if g=='money':
    R=pickle.load(open(F,'rb'))
    for nm,k in (('one buy',{}),('4 buys of $10',dict(maxbuys=4,stake=10.)),('1c+25% yes',dict(th=.01,rel=.25,side='yes')),('half, 2c',dict(w=.5,th=.02))):
        B=run(R,**k); brief(nm,B); ev=[]
        for b in B: ev+=[(b['b']-b['held']*3600,b['cost']),(b['b'],-b['cost'])]
        ev.sort(); c=np.cumsum([x[1] for x in ev]); print('   money tied up: usual',np.median(c).round(),'90%',np.percentile(c,90).round(),'most',c.max().round(),'days held',np.average([b['held']/24 for b in B],weights=[b['cost'] for b in B]).round(1))

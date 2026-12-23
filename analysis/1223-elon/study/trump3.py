import sys; from rules import *
import rules
rules.HS={a:tuple(2*x for x in v) for a,v in {-2:(.0045,.009,.011,.05),-1:(.0025,.0055,.009,.015),0:(.0015,.0045,.006,.0105)}.items()}
import os
mt=Model(T,a=float(os.environ.get("A",".39")),c=float(os.environ.get("C",".071")),half=6.,shift=.028,prior=22.)
R=rows(mt,first=20*86400,pre=60,lag=None if sys.argv[1]=='official' else float(sys.argv[1])); nm=sys.argv[1]
if nm=='official':
    late=[(x[1]-x[0])/3600 for x in P if x[1]-x[0]>1800]; import collections
    print(len(late),'posts more than 30 min late; hours',np.percentile(late,[10,50,90]).round(1),collections.Counter(datetime.fromtimestamp(x[0],NY).strftime('%Y-%m') for x in P if x[1]-x[0]>1800))
brief(nm+': 3c',run(R)); brief(nm+': 5c',run(R,th=.05)); brief(nm+': sold at fair +5c',run(R,out=.05)); brief(nm+': half, 2c',run(R,w=.5,th=.02)); brief(nm+': yes 1c+25%',run(R,th=.01,rel=.25,side='yes'))

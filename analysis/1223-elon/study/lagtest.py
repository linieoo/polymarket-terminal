"""The same fair-price bot with a slower or faster counter (5-minute prices, October to mid December)."""
import sys; from bytime import *
lag={'official':None,'5':5,'60':60,'300':300,'900':900}[sys.argv[1]]
R=rows(m,first=14*86400,since='2026-10-03',lag=lag,step=1800); A=[x for x in R if x['now']>=x['a']]
print('counter',sys.argv[1],'s behind',len(A)); logs(A)
for l in ((1,6),(6,24),(24,170)): say(f'edge 3c, {l[0]}-{l[1]} h left',buys(A,.03,left=l))
say('edge 3c',buys(A,.03)); say('edge 3c half and half',buys(A,.03,w=.5)); say('edge 5c',buys(A,.05))

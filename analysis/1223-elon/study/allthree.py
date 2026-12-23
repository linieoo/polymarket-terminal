"""One rule on the three sets that never saw each other: Musk (13 months), Trump (70 markets), six others (326 markets).
  WHO=elon python allthree.py make; WHO=trump python allthree.py make; then WHO=elon python allthree.py show"""
import sys, os, pickle; import rules; from rules import *
base={-2:(.0045,.009,.011,.05),-1:(.0025,.0055,.009,.015),0:(.0015,.0045,.006,.0105)}
if sys.argv[1]=='make':
    mt=Model(T) if WHO=='elon' else Model(T,a=.39,c=.162,half=6.,shift=.028,prior=22.)
    pickle.dump(rows(mt,first=(14 if WHO=='elon' else 20)*86400,pre=60),open(f'/tmp/all3-{WHO}.pkl','wb')); sys.exit()
SETS=dict(Musk=(1.,pickle.load(open('/tmp/all3-elon.pkl','rb'))),Trump=(2.,pickle.load(open('/tmp/all3-trump.pkl','rb'))),others=(2.,[x for h in ('WhiteHouse','khamenei_ir','tedcruz','cz_binance','ZelenskyyUa','NYCMayor') for x in pickle.load(open(f'/tmp/six-{h}.pkl','rb'))]))
def cell(B):
    wk={}
    for b in B: k=int((b['b']-ts('2025-11-03T05:00:00Z'))//(7*86400)); wk[k]=wk.get(k,0)+b['pnl']
    u=np.array([wk.get(i,0) for i in range(min(wk),max(wk)+1)]); c=sum(b['cost'] for b in B); held=np.average([b['held'] for b in B],weights=[b['cost'] for b in B])
    return f"{len(B):5d} {u.sum()/c*100:5.1f}% {u.mean():5.0f}$/w t{u.mean()/(u.std(ddof=1)/math.sqrt(len(u))):5.2f} {held:4.0f}h", u.mean()/(u.std(ddof=1)/math.sqrt(len(u)))
if __name__=='__main__':
    print(' '*40,'   '.join(f'{k:36s}' for k in SETS),' sum of t / sqrt 3')
    def go(nm,**kw):
        r=[]; 
        for k,(s,R) in SETS.items(): rules.HS={a:tuple(s*x for x in v) for a,v in base.items()}; r.append(cell(run(R,**kw)))
        print(f'{nm:40s}','   '.join(f'{x[0]:36s}' for x in r),f'{sum(x[1] for x in r)/math.sqrt(3):6.2f}',flush=True)
    go('t1: 3c, held')
    for o in (0.,.02,.03,.05,.08,.12): go(f'3c, sold at fair {o*100:+.0f}c',out=o)
    go('t2: half, 2c, held',w=.5,th=.02)
    for o in (0.,.02,.05): go(f'half, 2c, sold at (mixed) fair {o*100:+.0f}c',w=.5,th=.02,out=o)
    for o in (.02,.05): go(f'5c, sold at fair {o*100:+.0f}c',th=.05,out=o)
    for o in (.02,.05): go(f'3c, up to 4 buys 12 h apart, sold {o*100:+.0f}c',maxbuys=4,out=o)
    go('3c, up to 10 buys 6 h apart, sold +5c',maxbuys=10,again=6,out=.05)
    go('t4: yes, 1c+25%, held',th=.01,rel=.25,side='yes'); 
    for o in (.02,.05): go(f'yes, 1c+25%, sold {o*100:+.0f}c',th=.01,rel=.25,side='yes',out=o)
    go('both, 1c+25%, held',th=.01,rel=.25); go('both, 1c+25%, sold +5c',th=.01,rel=.25,out=.05)
    go('3c, from 60 h before, sold +5c',pre=60,out=.05); go('3c, only while it runs, sold +5c',pre=0,out=.05); go('3c, not in the last 12 h, sold +5c',stop=12,out=.05)

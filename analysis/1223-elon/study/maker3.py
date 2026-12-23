from maker2 import *
import maker2
def total(o,cond,nm):
    a={k:[] for k in ('L','J','S','F')}; n=0; one=0
    ev={}
    for x in o:
        with np.errstate(invalid='ignore'): j=cond(x)&(x['m']>=.02)&(x['m']<=.98)
        n+=j.sum(); one+=(j&x['one']).sum(); [a[k].append(x[k][j]) for k in a]; ev[x['slug'][-26:]]=(x['L'][j].sum(),x['S'][j].sum())
    a={k:np.concatenate(v) for k,v in a.items()}; dd=max(n/1440,1e-9)
    print(f"  {nm:26s} {dd:6.1f} bucket-days, with an order {one/max(n,1)*100:3.0f}% | shares {a['S'].sum():8.0f}, gained on trades {-a['L'].sum():8.1f}$ = {-a['L'].sum()/max(a['S'].sum(),1)*100:5.2f}c a share, on jumps {-a['J'].sum():8.1f}$"); return ev
for back in (.05,.2,.4):
    for guard in (None,0.,.01,.02,.03,.05):
        o=sim(back,guard); print('back',back,'our fair price at least',guard,'better than the order')
        e=total(o,lambda x:x['h']>0,'all')
        total(o,lambda x:(x['h']<24),'last 24 h'); total(o,lambda x:(x['h']>=24)&x['started'],'before that'); total(o,lambda x:~x['started'],'before the start')
    if back==.2: print({k:(round(-v[0]),round(v[1])) for k,v in e.items()})
